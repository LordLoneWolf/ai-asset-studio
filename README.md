# AI Asset Studio

**0.4.0 alpha · Blender · Windows**

Queue reference images in Blender, generate textured meshes with a local TRELLIS Studio installation, and arrange the results in a grid or along an axis. Save a combined Blender scene or export a selected asset as FBX.

[Download the Blender add-on](https://github.com/LordLoneWolf/ai-asset-studio/releases/download/v0.4.0-alpha.1/ai_asset_studio-0.4.0.zip) · [First run](#first-run) · [Contribute without a GPU](CONTRIBUTING.md)

## TRELLIS gallery

[![Seventeen TRELLIS models rendered in Blender, including a corner shop, vehicles, boats and plants](examples/Trellis_Gallery_17.png)](examples/)

[Browse all 17 full-size renders](examples/) · 1400 × 1400 PNGs

The models were scaled using estimated dimensions and rendered individually in Blender Cycles. Each tile has its own framing.

## Individual renders

All 17 models used the **TRELLIS.2 High preset** with a generation resolution of 1024, a target of 300,000 triangles and two 2048 × 2048 texture images per model. Each polygon is a triangle. The counts below were measured in Blender and verified against the generation logs. Select any image to open the 1400 × 1400 render.

| | | |
|:---:|:---:|:---:|
| [![Corner Shop](examples/Corner_Shop.png)](examples/Corner_Shop.png)<br>**Corner Shop**<br>286,688 triangles | [![Bengaluru Apartment](examples/Bengaluru_Apartment.png)](examples/Bengaluru_Apartment.png)<br>**Bengaluru Apartment**<br>294,297 triangles | [![Bus Shelter](examples/Bus_Shelter.png)](examples/Bus_Shelter.png)<br>**Bus Shelter**<br>299,724 triangles |
| [![Overgrown Cottage](examples/Overgrown_Cottage.png)](examples/Overgrown_Cottage.png)<br>**Overgrown Cottage**<br>296,586 triangles | [![Overgrown Utility Building](examples/Overgrown_Utility_Building.png)](examples/Overgrown_Utility_Building.png)<br>**Overgrown Utility Building**<br>289,146 triangles | [![Motorcycle](examples/Motorcycle.png)](examples/Motorcycle.png)<br>**Motorcycle**<br>292,770 triangles |
| [![Cargo Trike](examples/Cargo_Trike.png)](examples/Cargo_Trike.png)<br>**Cargo Trike**<br>287,789 triangles | [![Tram](examples/Tram.png)](examples/Tram.png)<br>**Tram**<br>296,178 triangles | [![Overgrown Bus](examples/Overgrown_Bus.png)](examples/Overgrown_Bus.png)<br>**Overgrown Bus**<br>284,478 triangles |
| [![Forklift](examples/Forklift.png)](examples/Forklift.png)<br>**Forklift**<br>297,853 triangles | [![Rowboat](examples/Rowboat.png)](examples/Rowboat.png)<br>**Rowboat**<br>293,239 triangles | [![Fishing Boat](examples/Fishing_Boat.png)](examples/Fishing_Boat.png)<br>**Fishing Boat**<br>286,075 triangles |
| [![Coffee Cart](examples/Coffee_Cart.png)](examples/Coffee_Cart.png)<br>**Coffee Cart**<br>286,294 triangles | [![Air Compressor](examples/Air_Compressor.png)](examples/Air_Compressor.png)<br>**Air Compressor**<br>287,190 triangles | [![Portable Generator](examples/Portable_Generator.png)](examples/Portable_Generator.png)<br>**Portable Generator**<br>293,027 triangles |
| [![Tropical Plant Cluster](examples/Tropical_Plant_Cluster.png)](examples/Tropical_Plant_Cluster.png)<br>**Tropical Plant Cluster**<br>290,761 triangles | [![Floating Plant Cluster](examples/Floating_Plant_Cluster.png)](examples/Floating_Plant_Cluster.png)<br>**Floating Plant Cluster**<br>291,051 triangles | **17 models**<br>4,953,146 triangles<br>[Mesh details](examples/README.md) |

## Layout demo

![Six miniature buildings shown in a compact grid, a wider grid and one row](layout-demo.gif)

**Try the layout controls.** Set the grid to three columns and change the gap from 0.38 m to 1.48 m. Switch to X axis with a 0.25 m gap to compare all six in one row. Use **Refresh / Arrange Assets** after each change.

These original Blender models demonstrate the layout code. The camera reframes each arrangement. The demo does not show TRELLIS generation.

## Before installing

This add-on orchestrates external software. It does not include a model, Python runtime or inference engine. Install [TRELLIS Studio](https://github.com/yoslo59/TRELLIS-Studio) separately and verify that it can generate a model on its own. The development setup used Studio revision `40afd6d7eeec0f6cbfddb878d318a1d8dc261478` and [Microsoft TRELLIS.2-4B](https://github.com/microsoft/TRELLIS.2). Each dependency has its own license and requirements.

The current adapter expects Windows and a folder named `TRELLIS-Studio` containing `.venv/Scripts/python.exe`, `worker.py`, `engine/trellis2` and `models/trellis2/pipeline.json` with the required weights. The Microsoft model repository alone does not provide the Studio worker.

## First run

1. Use the installable ZIP from Releases, or build it from this repository with Python 3 using `python package_addon.py`.
2. In Blender Preferences, use **Install from Disk** and select `ai_asset_studio-0.4.0.zip`. Enable AI Asset Studio.
3. In the 3D Viewport, press **N** and open **AI Studio**. Set **Workspace** to a new writable folder. Keep legacy SAM queues separate.
4. Set **AI installations** to the parent of `TRELLIS-Studio`. Click **Connect Installed Backends**. Only TRELLIS needs to be configured for the default mode.
5. Keep **TRELLIS only** enabled. Choose **Fast** before adding a single image. Click **Start Batch**. Inspect the preview and the asset folder for `01_trellis.glb`.

| Preset | Generation resolution | Triangle target | Texture size |
| --- | ---: | ---: | ---: |
| Fast | 512 | 50,000 | 1024 |
| Balanced | 512 | 120,000 | 2048 |
| High | 1024 | 300,000 | 2048 |

Targets are approximate. Direct outputs use a nominal height of one metre. Check scale before production use. Each asset starts a separate Studio process. Pause and stop take effect between assets.

## Validation and limitations

On Windows with Blender 5.1.1 and an RTX 4060 Ti 16 GB, a separate Fast worker run produced a 49,870-triangle mesh. Blender imported the result with two 1K textures and exported FBX and a combined scene. The complete button-to-export workflow and higher presets still need independent testing. The manifest minimum is Blender 4.3.

Disabling TRELLIS-only mode enables experimental RealScale, UltraShape and Hunyuan Paint stages. These require separate local integrations, including the SAM runtime for UltraShape. Single-view painting has previously failed. Use the default mode for initial testing.

## Privacy and troubleshooting

Use trusted backend directories and workspaces. The add-on executes local Python scripts configured there. The public build excludes the source collector. See [third-party notices](THIRD_PARTY.md) before enabling optional backends.

For bug reports include Blender version, GPU, Studio revision, preset and a redacted error excerpt from the worker log.

## License

The add-on is distributed under GPL-3.0-or-later. See [LICENSE](LICENSE).
