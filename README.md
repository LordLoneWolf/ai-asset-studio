<h1 align="center">AI Asset Studio</h1>

<p align="center"><strong>Turn reference images into textured 3D assets inside Blender.</strong><br>
Queue a folder of images, generate meshes locally with TRELLIS.2, then arrange the results in a scene or export a single asset as FBX.</p>

<p align="center">
<a href="https://github.com/LordLoneWolf/ai-asset-studio/releases"><img alt="Latest release including prereleases" src="https://img.shields.io/github/v/release/LordLoneWolf/ai-asset-studio?include_prereleases&color=e87942"></a>
<a href="https://github.com/LordLoneWolf/ai-asset-studio/actions/workflows/checks.yml"><img alt="Blender add-on checks" src="https://github.com/LordLoneWolf/ai-asset-studio/actions/workflows/checks.yml/badge.svg?branch=main"></a>
<a href="LICENSE"><img alt="License" src="https://img.shields.io/github/license/LordLoneWolf/ai-asset-studio"></a>
<a href="https://github.com/LordLoneWolf/ai-asset-studio/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/LordLoneWolf/ai-asset-studio?style=flat&color=e87942"></a>
</p>

<p align="center"><strong><a href="https://github.com/LordLoneWolf/ai-asset-studio/releases/download/v0.4.1-alpha.1/ai_asset_studio-0.4.1.zip">Download 0.4.1 alpha</a></strong> &nbsp; · &nbsp; <a href="#before-installing">Quick start</a> &nbsp; · &nbsp; <a href="#individual-renders">Gallery</a> &nbsp; · &nbsp; <a href="#how-the-pipeline-works">Pipeline &amp; research</a> &nbsp; · &nbsp; <a href="#performance">Benchmarks</a> &nbsp; · &nbsp; <a href="#roadmap">Roadmap</a> &nbsp; · &nbsp; <a href="https://github.com/LordLoneWolf/ai-asset-studio/discussions">Discussions</a> &nbsp; · &nbsp; <a href="CONTRIBUTING.md">Contribute</a></p>

[![A corner shop at a bus stop with a weathered bus, motorcycle and coffee cart, rendered together in Blender](studio-banner.png)](examples/)

**Windows · Blender 4.3+ · Local generation** — Install TRELLIS Studio and its weights separately. Start with **TRELLIS only** for a textured GLB. The optional full pipeline adds scale estimation, geometry refinement and material painting.

## Workflow

```mermaid
flowchart LR
  A[Reference image] --> B[TRELLIS.2]
  B -->|Default| C[Textured GLB]
  B -. Experimental .-> D[RealScale]
  D --> E[UltraShape]
  E --> F[Hunyuan Paint]
  F --> G[Painted GLB]
```

[How physical scale is estimated](#2-realscale) · [Compare checkpoints](#how-the-pipeline-works) · [See the layout demo](#layout-demo)

## Before installing

This add-on orchestrates external software. It does not include a model, Python runtime or inference engine. Install [TRELLIS Studio](https://github.com/yoslo59/TRELLIS-Studio) separately and verify that it can generate a model on its own. The development setup used Studio revision `40afd6d7eeec0f6cbfddb878d318a1d8dc261478` and [Microsoft TRELLIS.2-4B](https://github.com/microsoft/TRELLIS.2). Each dependency has its own license and requirements.

The current adapter expects Windows and a folder named `TRELLIS-Studio` containing `.venv/Scripts/python.exe`, `worker.py`, `engine/trellis2` and `models/trellis2/pipeline.json` with the required weights. The Microsoft model repository alone does not provide the Studio worker.

## First run

1. Use the installable ZIP from Releases, or build it from this repository with Python 3 using `python package_addon.py`.
2. In Blender Preferences, use **Install from Disk** and select `ai_asset_studio-0.4.1.zip`. Enable AI Asset Studio.
3. In the 3D Viewport, press **N** and open **AI Studio**. Set **Workspace** to a new writable folder. Keep legacy SAM queues separate.
4. Set **AI installations** to the parent of `TRELLIS-Studio`. Click **Connect Installed Backends**. Only TRELLIS needs to be configured for the default mode.
5. Keep **TRELLIS only** enabled. Choose **Fast** before adding a single image. Click **Start Batch**. Inspect the preview and the asset folder for `01_trellis.glb`.

| Preset | Generation resolution | Triangle target | Texture size |
| --- | ---: | ---: | ---: |
| Fast | 512 | 50,000 | 1024 |
| Balanced | 512 | 120,000 | 2048 |
| High | 1024 | 300,000 | 2048 |

Targets are approximate. Direct outputs use a nominal height of one metre. Check scale before production use. Each asset starts a separate Studio process. Pause and stop take effect between assets.

## Performance

**Test setup** · Windows, Blender 5.1.1 and an NVIDIA RTX 4060 Ti with 16 GB VRAM. This is the machine used for the examples. A minimum VRAM requirement has not been established.

| TRELLIS.2 High · 17 gallery assets | Observed result |
| --- | --- |
| Median worker time per asset | 4 min 40 s |
| Shortest to longest run | 2 min 08 s to 18 min 46 s |
| Worker-reported peak VRAM across runs | 2.81 to 12.05 GiB |
| Final triangles per mesh | 284,478 to 299,724 |
| Texture images per model | 2 × 2048 × 2048 |

These figures come from the 17 matching TRELLIS Studio worker logs. Timing includes model loading, generation and texture baking. It excludes the optional stages and Blender studio renders. The worker records its own memory use, so allow additional room for Blender and other applications.

## TRELLIS gallery

[![Seventeen TRELLIS models rendered in Blender, including a corner shop, vehicles, boats and plants](examples/Trellis_Gallery_17.png)](examples/)

[Browse all 17 full-size renders](examples/) · 1400 × 1400 PNGs

The models were scaled using estimated dimensions and rendered individually in Blender Cycles. Each tile has its own framing.

## Individual renders

All 17 models used the **TRELLIS.2 High preset** with a generation resolution of 1024, a target of 300,000 triangles and two 2048 × 2048 texture images per model. Each polygon is a triangle. The counts below were measured in Blender and verified against the generation logs. Select any image to open the 1400 × 1400 render.

| | |
|:---:|:---:|
| [![Corner Shop](examples/Corner_Shop.png)](examples/Corner_Shop.png)<br>**Corner Shop** · 286,688 triangles | [![Bengaluru Apartment](examples/Bengaluru_Apartment.png)](examples/Bengaluru_Apartment.png)<br>**Bengaluru Apartment** · 294,297 triangles |
| [![Bus Shelter](examples/Bus_Shelter.png)](examples/Bus_Shelter.png)<br>**Bus Shelter** · 299,724 triangles | [![Overgrown Cottage](examples/Overgrown_Cottage.png)](examples/Overgrown_Cottage.png)<br>**Overgrown Cottage** · 296,586 triangles |
| [![Overgrown Utility Building](examples/Overgrown_Utility_Building.png)](examples/Overgrown_Utility_Building.png)<br>**Overgrown Utility Building** · 289,146 triangles | [![Motorcycle](examples/Motorcycle.png)](examples/Motorcycle.png)<br>**Motorcycle** · 292,770 triangles |
| [![Cargo Trike](examples/Cargo_Trike.png)](examples/Cargo_Trike.png)<br>**Cargo Trike** · 287,789 triangles | [![Tram](examples/Tram.png)](examples/Tram.png)<br>**Tram** · 296,178 triangles |
| [![Overgrown Bus](examples/Overgrown_Bus.png)](examples/Overgrown_Bus.png)<br>**Overgrown Bus** · 284,478 triangles | [![Forklift](examples/Forklift.png)](examples/Forklift.png)<br>**Forklift** · 297,853 triangles |
| [![Rowboat](examples/Rowboat.png)](examples/Rowboat.png)<br>**Rowboat** · 293,239 triangles | [![Fishing Boat](examples/Fishing_Boat.png)](examples/Fishing_Boat.png)<br>**Fishing Boat** · 286,075 triangles |
| [![Coffee Cart](examples/Coffee_Cart.png)](examples/Coffee_Cart.png)<br>**Coffee Cart** · 286,294 triangles | [![Air Compressor](examples/Air_Compressor.png)](examples/Air_Compressor.png)<br>**Air Compressor** · 287,190 triangles |
| [![Portable Generator](examples/Portable_Generator.png)](examples/Portable_Generator.png)<br>**Portable Generator** · 293,027 triangles | [![Tropical Plant Cluster](examples/Tropical_Plant_Cluster.png)](examples/Tropical_Plant_Cluster.png)<br>**Tropical Plant Cluster** · 290,761 triangles |
| [![Floating Plant Cluster](examples/Floating_Plant_Cluster.png)](examples/Floating_Plant_Cluster.png)<br>**Floating Plant Cluster** · 291,051 triangles | **17 models** · 4,953,146 triangles<br>[Full image index](examples/README.md) |

## How the pipeline works

**TRELLIS only** is the default. It takes one reference image and produces a textured mesh. Turn it off to try the experimental four-stage pipeline. Each successful stage saves a GLB in the asset folder so you can compare the results in Blender.

| Stage | What changes | Checkpoint |
| --- | --- | --- |
| 1. TRELLIS.2 | Builds the shape and initial materials | `01_trellis.glb` |
| 2. RealScale | Estimates one scale factor for the whole mesh | `02_scale.glb` |
| 3. UltraShape | Rebuilds surface geometry using the image and mesh | `03_ultra.glb` |
| 4. Hunyuan Paint | Generates materials for the refined surface | `04_paint.glb` |

**About the gallery** — The 17 examples show TRELLIS.2 High outputs scaled separately for presentation. They demonstrate the first stage. They do not validate physical dimensions or the full experimental pipeline.

### 1. TRELLIS.2

<details>
<summary>From pixels to a textured mesh · Research paper and method</summary>

The local TRELLIS Studio worker uses Microsoft's TRELLIS.2-4B model to infer a 3D object from the reference. Its [O-Voxel representation](https://arxiv.org/abs/2512.14692) stores shape and surface appearance together in a sparse 3D grid. The worker converts that representation into a triangle mesh and textures for Blender. Surfaces hidden from the camera are inferred, so rotate the model and inspect the back and underside.

The first checkpoint uses a nominal height of one metre. A coffee cart and an apartment can therefore arrive at the same height even when both have plausible proportions.

</details>

### 2. RealScale

<details>
<summary>Metric scale estimation and calibration · Research paper and method</summary>

**How can one photo suggest a physical size?** A tabletop model photographed up close can occupy the same pixels as a building photographed from far away. [MoGe-2](https://arxiv.org/abs/2507.02546) learns to predict scene geometry and metric scale from images. Its point map gives an estimated 3D position in metres for each valid pixel. The RealScale helper then fits the generated mesh to those predictions.

1. **Isolate the object.** Use the image alpha channel or an automatic foreground mask. Keep valid object points with positive depth and trim extreme coordinates.
2. **Align the visible surface.** The helper tries several starting orientations. At each iteration it pairs visible image points with nearby mesh samples, discards the worst 15% of matches and updates rotation, translation and one uniform scale factor. This is a trimmed form of iterative closest point registration.
3. **Apply the scale.** Blender multiplies all three axes by the same metres-per-mesh-unit factor, preserving proportions. It records the resulting bounding dimensions for the following stages.

For example, a mesh 1.5 units long with a fitted factor of 2 metres per unit becomes **3 metres long**. This is an illustrative calculation. The alignment score measures how closely the surfaces fit, not the accuracy of the predicted metres. A good fit can still give the wrong size.

**Check scale before use.** Inspect `scale_mask_preview.png` for background leakage. Cropped objects, isolated cutouts and stylized art can lack reliable size cues. If a real dimension is known, use it to calibrate the asset. For a cart estimated at 2.4 m but measured at 2.0 m, multiply all axes by 2.0 / 2.4 ≈ 0.833.

</details>

### 3. UltraShape

<details>
<summary>Surface refinement and geometry checks · Research paper and method</summary>

The add-on uses the [UltraShape 1.0 refinement stage](https://arxiv.org/abs/2512.21185). It samples the surface and sharp edges of the scaled mesh, converts those samples into occupied grid cells and uses the reference image to guide a new surface. The cells tell the model where the object is, while the model predicts finer geometry within that region.

Blender restores the saved bounding dimensions after refinement. Matching those outer dimensions does not guarantee that individual parts stayed the same. Compare the two meshes in solid shading. Check wheel openings, railings and other thin features before painting. Triangle counts and topology can change.

</details>

### 4. Hunyuan Paint

<details>
<summary>Multi-view painting and PBR materials · Research paper and method</summary>

[Hunyuan3D 2.1 Paint](https://arxiv.org/abs/2506.15442) uses the reference image and the refined shape to generate surface appearance. The adapter can select one to six views of the mesh for painting. These are virtual camera views of one mesh, not extra input photographs for TRELLIS. The adapter transfers the painted result from a working mesh back to the detailed surface and packs the GLB.

**Physically based rendering (PBR)** describes how a material responds to light. Base color gives the surface its color, roughness controls the spread of reflections, and metallic distinguishes exposed metal from materials such as paint or rubber. On the generator, inspect the painted housing and metal frame under a moving light. Check seams and hidden faces as well. These material properties are inferred from appearance.

</details>

The papers describe the underlying models. Masking, mesh alignment, checkpoint handling and material transfer are integration choices. See [third-party requirements and licenses](THIRD_PARTY.md) before enabling optional stages.

## Layout demo

![Six miniature buildings shown in a compact grid, a wider grid and one row](layout-demo.gif)

**Try the layout controls.** Set the grid to three columns and change the gap from 0.38 m to 1.48 m. Switch to X axis with a 0.25 m gap to compare all six in one row. Use **Refresh / Arrange Assets** after each change.

These original Blender models demonstrate the layout code. The camera reframes each arrangement. The demo does not show TRELLIS generation.

## Validation and limitations

On Windows with Blender 5.1.1 and an RTX 4060 Ti 16 GB, a separate Fast worker run produced a 49,870-triangle mesh. Blender imported the result with two 1K textures and exported FBX and a combined scene. The complete button-to-export workflow still needs independent testing. The manifest minimum is Blender 4.3.

Disabling TRELLIS-only mode enables experimental RealScale, UltraShape and Hunyuan Paint stages. These require separate local integrations, including the SAM runtime for UltraShape. Single-view painting has previously failed. Use the default mode for initial testing.

## Privacy and troubleshooting

Use trusted backend directories and workspaces. The add-on executes local Python scripts configured there. The public build excludes the source collector. See [third-party notices](THIRD_PARTY.md) before enabling optional backends.

For bug reports include Blender version, GPU, Studio revision, preset and a redacted error excerpt from the worker log.

## Roadmap

The items below are planned or under evaluation. Existing features and alpha limitations are documented above.

| Priority | Area | Status | Notes |
| --- | --- | --- | --- |
| Next | **Individual model selection** | Planned | Run TRELLIS.2, RealScale, UltraShape or Hunyuan Paint on their own, combine compatible stages, or feed an existing mesh directly into downstream stages |
| Next | **TRELLIS multi-view generation** | Investigating | Verifying local TRELLIS backend capabilities first before committing to multi-view input support |
| Next | **End-to-end pipeline validation** | Planned | Full button-to-export testing across presets and multi-stage checkpoints |
| Next | **Hunyuan Paint reliability** | Planned | Diagnose single-view painting failures and harden texture transfer |
| Later | **UniRig auto-rigging** | Planned | Add automatic skeleton prediction and skinning via [UniRig](https://arxiv.org/abs/2504.12451) (MIT, external install) as an optional downstream stage for compatible meshes |
| Later | **SkinTokens auto-rigging** | Evaluating | Evaluate [SkinTokens](https://github.com/VAST-AI-Research/SkinTokens) ([arXiv:2602.04805](https://arxiv.org/abs/2602.04805), MIT, external install), the unified autoregressive successor to UniRig, as a rigging backend option |
| Later | **UniMate animation** | Planned | Animate rigged assets from text prompts via [UniMate](https://github.com/Friedrich-M/UniMate) ([arXiv:2609.05415](https://arxiv.org/abs/2609.05415), MIT, external install), including rig preprocessing and animated GLB/FBX export |
| Later | **Setup & workflow polish** | Proposed | Guided backend installation, GPU memory optimization, input-vs-output comparisons and turntable videos |

## Community & contributing

Share results, ideas or setup questions in [GitHub Discussions](https://github.com/LordLoneWolf/ai-asset-studio/discussions), or read the [contributor guide](CONTRIBUTING.md) to run the offline test suite with no GPU or Blender installation required.

Browse open [`good first issue`](https://github.com/LordLoneWolf/ai-asset-studio/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) tasks or start with one of the current test-only issues:

- [#7 — Test grid spacing when the last row is incomplete](https://github.com/LordLoneWolf/ai-asset-studio/issues/7) (`good first issue`, `help wanted`)
- [#8 — Test that GLB checkpoint validation stays lightweight](https://github.com/LordLoneWolf/ai-asset-studio/issues/8) (`help wanted`)

## License

The add-on is distributed under GPL-3.0-or-later. See [LICENSE](LICENSE).
