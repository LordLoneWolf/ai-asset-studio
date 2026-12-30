"""Nonblocking stage-by-stage Blender orchestration."""
import subprocess
import os
import sys
import time
import traceback
import uuid
from pathlib import Path

import bpy

from .core import Queue, STAGES, LABELS, save_json, read_json
from . import blender_assets

CONTROLLER = None


class Controller:
    def __init__(self, root, gap, columns, mode, preview=True, skip_failed=True, only_t2=True):
        self.stages = STAGES[:1] if only_t2 else STAGES
        self.queue = Queue(root)
        self.config = None
        self.gap, self.columns, self.mode = gap, columns, mode
        self.preview, self.skip_failed = preview, skip_failed
        self.scene = bpy.context.scene
        self.stage_index = -1
        self.process = None
        self.run_dir = None
        self.current_jobs = []
        self.handled = set()
        self.log_handle = None
        self.running = False
        self.paused = False
        self.stopping = False
        self.abandon_scene = False
        self.message = "Ready"
        self.lock = self.queue.root / ".run.lock"

    def start(self):
        try:
            with self.lock.open("x", encoding="utf-8") as f:
                f.write("AI Asset Studio is running. Remove only after all workers have exited.\n")
        except FileExistsError:
            raise RuntimeError("Queue is locked. If Blender crashed, verify all previous workers exited before deleting .run.lock.")
        try:
            self.queue.validate_checkpoints()
            self.config = self.queue.validate_backends(self.stages)
            self.running = True
            self.message = "Preparing batch"
            bpy.app.timers.register(self.tick, first_interval=0.1, persistent=True)
        except Exception:
            self.running = False
            self.lock.unlink(missing_ok=True)
            raise

    def control(self, command):
        if self.run_dir:
            save_json(self.run_dir / "control.json", {"command": command})

    def pause(self):
        if not self.stopping:
            self.paused = True
            self.control("pause")
            self.message = "Pause requested — after current asset"

    def resume(self):
        if not self.stopping:
            self.paused = False
            self.control("run")
            self.message = "Resuming"

    def stop(self):
        self.stopping = True
        self.paused = False
        self.control("stop")
        self.message = "Stopping after current asset"

    def launch(self, stage, jobs):
        self.run_dir = self.queue.root / "runs" / (time.strftime("%Y%m%d-%H%M%S") + "_" + stage + "_" + uuid.uuid4().hex[:8])
        self.run_dir.mkdir(parents=True)
        self.current_jobs = jobs
        self.handled = set()
        cfg = self.config["backends"][stage]
        tasks = [self.queue.task(job, stage, self.run_dir / "raw" / (job["id"] + ".glb")) for job in jobs]
        ready = []
        for job, task in zip(jobs,tasks):
            task["sam_mask"] = job["stages"]["trellis"].get("metadata",{}).get("mask")
            if stage == "scale" and Path(cfg["adapter"]).name == "scale.py":
                try:
                    vertices = blender_assets.sample_vertices(task["input_mesh"])
                    path = self.run_dir / (job["id"] + "_vertices.json")
                    save_json(path, vertices)
                    task["vertices_file"] = str(path)
                except Exception as exc:
                    job["stages"][stage] = {"state":"failed","error":str(exc)}
                    self.handled.add(job["id"])
                    self.queue.save()
                    continue
            ready.append(task)
        tasks = ready
        if not tasks:
            self.message = f"{LABELS[stage]}: no valid inputs"
            self.run_dir = None
            if not self.skip_failed:
                self.stopping = True
            return
        manifest = self.run_dir / "manifest.json"
        save_json(manifest, {"stage": stage, "adapter": cfg["adapter"], "settings": cfg.get("settings", {}), "tasks": tasks})
        self.control("run")
        self.log_handle = (self.run_dir / "worker.log").open("w", encoding="utf-8")
        self.message = f"{LABELS[stage]}: loading model for {len(jobs)} assets"
        try:
            env=os.environ.copy()
            env.pop("PYTHONHOME",None);env.pop("PYTHONPATH",None)
            env.update(PYTHONUNBUFFERED="1",PYTHONIOENCODING="utf-8")
            kwargs = {"cwd": cfg.get("cwd") or str(Path(cfg["adapter"]).parent),
                      "stdout": self.log_handle, "stderr": subprocess.STDOUT, "env":env}
            if sys.platform == "win32":
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            self.process = subprocess.Popen([cfg["python"], "-u", str(Path(__file__).with_name("worker.py")), str(manifest)], **kwargs)
        except Exception:
            self.log_handle.close()
            self.log_handle = None
            raise

    def consume_results(self, stage):
        changed = False
        for job in self.current_jobs:
            uid = job["id"]
            if uid in self.handled:
                continue
            rp = self.run_dir / "results" / (uid + ".json")
            if not rp.exists():
                continue
            self.handled.add(uid)
            try:
                result = read_json(rp)
                if not result["ok"]:
                    raise RuntimeError(result["error"])
                # Only accept output from the known unique run directory.
                raw = self.run_dir / "raw" / (uid + ".glb")
                min_triangles = None
                if stage == "paint":
                    source_triangles = job["stages"]["ultra"].get("triangles")
                    if source_triangles:
                        min_triangles = int(source_triangles * .95 + .999999)
                dims, triangles = blender_assets.normalize_checkpoint(raw, self.queue.checkpoint(job, stage), stage, job["dimensions"], min_triangles, float(result.get("metadata",{}).get("meters_per_mesh_unit",1.0)))
                if stage == "scale":
                    job["dimensions"] = dims
                job["stages"][stage] = {"state": "done", "metadata": result.get("metadata", {}), "triangles": triangles, "log": str(self.run_dir / "worker.log")}
            except Exception as exc:
                job["stages"][stage] = {"state": "failed", "error": str(exc), "log": str(self.run_dir / "worker.log")}
                if not self.skip_failed:
                    self.stop()
            self.queue.save()
            changed = True
        if changed and self.preview:
            try:
                blender_assets.rebuild(self.queue, self.gap, self.columns, self.mode)
            except Exception:
                # Scene preview errors must not destroy completed disk checkpoints.
                traceback.print_exc()

    def release(self):
        if self.log_handle:
            self.log_handle.close()
            self.log_handle = None
        self.process = None
        self.run_dir = None

    def redraw(self):
        if bpy.context.window_manager:
            for window in bpy.context.window_manager.windows:
                if window.screen:
                    for area in window.screen.areas:
                        if area.type == 'VIEW_3D':
                            area.tag_redraw()

    def finish(self, message):
        self.running = False
        self.message = message
        self.lock.unlink(missing_ok=True)
        self.redraw()

    def tick(self):
        if not self.running:
            return None
        try:
            if self.abandon_scene:
                if self.process is not None and self.process.poll() is None:
                    return .5
                for j in self.queue.jobs:
                    for stage in STAGES:
                        if j["stages"][stage]["state"] == "running":
                            j["stages"][stage] = {"state": "pending"}
                self.queue.save()
                self.release()
                self.finish("Stopped because original scene was closed. Checkpoints preserved.")
                return None
            # Keep Blender data access on its main thread, and never import into a different scene.
            if bpy.context.scene != self.scene or bpy.context.mode != 'OBJECT':
                self.message = "Return to the original scene in Object Mode to finalize outputs"
                self.redraw()
                return .5
            if self.process is not None:
                stage = STAGES[self.stage_index]
                self.consume_results(stage)
                status_path = self.run_dir / "status.json"
                status = read_json(status_path) if status_path.exists() else {"state": "loading"}
                state = status.get("state")
                self.message = f"{LABELS[stage]}: {len(self.handled)}/{len(self.current_jobs)} • {state}"
                active_job = status.get("job")
                if stage=="trellis" and active_job and state=="running":
                    try:
                        live=read_json(self.run_dir/"raw"/active_job/"status.json")
                        self.message=f"TRELLIS.2 {len(self.handled)+1}/{len(self.current_jobs)}  {live['progress']}%  {live['stage']}"
                    except (OSError, ValueError, KeyError):
                        pass
                if state == "running" and active_job not in self.handled:
                    for job in self.current_jobs:
                        if job["id"] == active_job and job["stages"][stage]["state"] == "pending":
                            job["stages"][stage]["state"] = "running"
                            self.queue.save()
                rc = self.process.poll()
                if rc is None:
                    self.redraw()
                    return .4
                self.consume_results(stage)
                for job in self.current_jobs:
                    if job["id"] not in self.handled:
                        if self.stopping:
                            job["stages"][stage] = {"state": "pending"}
                        else:
                            job["stages"][stage] = {"state": "failed",
                                "error": status.get("error") or f"Worker exited ({rc}) before producing output.",
                                "log": str(self.run_dir / "worker.log")}
                self.queue.save()
                self.release()  # prior model process is fully exited before next stage.
                if rc and not self.skip_failed:
                    self.stopping = True
            if self.stopping:
                self.finish("Queue stopped. Completed checkpoints saved.")
                return None
            if self.paused:
                self.message = "Paused at stage boundary"
                self.redraw()
                return .4
            while self.stage_index + 1 < len(self.stages):
                self.stage_index += 1
                stage = STAGES[self.stage_index]
                jobs = self.queue.eligible(stage)
                if jobs:
                    self.launch(stage, jobs)
                    self.redraw()
                    return .4
            completed, failures = self.queue.job_counts(self.stages)
            self.finish(f"Batch finished: {completed} complete, {failures} failed.")
            if completed:
                try:
                    blender_assets.rebuild(self.queue, self.gap, self.columns, self.mode)
                except Exception:
                    traceback.print_exc()
            return None
        except Exception as exc:
            traceback.print_exc()
            if self.process is not None and self.process.poll() is None:
                self.stop()
                self.message = f"Controller error; waiting for worker to stop: {exc}"
                # Do not start another worker while this process is alive.
                return 1.
            self.release()
            self.finish(f"Error: {exc}")
            return None


def active():
    return CONTROLLER is not None and CONTROLLER.running


def start(root, **kwargs):
    global CONTROLLER
    if active():
        raise RuntimeError("A batch is already running.")
    CONTROLLER = Controller(root, **kwargs)
    CONTROLLER.start()
    return CONTROLLER
