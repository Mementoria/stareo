# Stareo

Hidden-picture stereograms you can 3D print.

Stareo turns a 3D model into a flat, multicolor panel that you can 3D print. The panel looks like a repeating pattern, but if you relax your eyes as if looking through it, the model appears in depth. This kind of image is called an autostereogram.

Stareo is planned as three parts that share one SVG format. Two of them are in this repository so far:

- **Web app** (`web/`): will make a stereogram SVG from a 3D model in your browser. It is designed to work without uploading your models or images anywhere. It will be published at <https://mementoria.github.io/stareo/>.
- **MakerWorld customizer** (`customizer/`): an OpenSCAD model for MakerWorld's Parametric Model Maker. It hides text and symbols in a printable multicolor panel, and a planned upload mode will build the panel from the web app's SVG. See [customizer/README.md](customizer/README.md).
- **Python reference** (`python/`): the reference pipeline that the other two are meant to match. It rebuilds the printed designs and writes the sample stereogram SVG. See [python/README.md](python/README.md).

**Status:** early setup. The Python reference and the customizer's text mode are in place, with their tests running in CI. Upload mode follows the [platform check](docs/platform-check.md) on MakerWorld. The web app isn't built yet: for now, its address holds a first page that offers the sample stereogram SVG and links to the [Sunset Benchy listing on MakerWorld](https://makerworld.com/en/models/3348336) and to this repository.

## Licenses

Stareo uses more than one license. The MIT License that GitHub shows for this repository doesn't cover every file: print files are under a non-commercial license, and files made by others keep their own.

- **Code** is under the MIT License (see `LICENSE`). That covers the web app, the Python reference's code, the customizer's `.scad` files, the documentation and the web app's own images.
- **Print files** are under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). They are 3MF projects, 3D model files (STL, OBJ and STEP), anything else in a `samples/` folder (`.scad` files stay MIT), the platform check's SVGs in `customizer/platform-check/`, and photos of prints in `docs/photos/` and `makerworld/photos/`. The printer settings inside a Bambu Studio project 3MF are the exception: they keep the GNU AGPL 3.0, as the next item explains. You may share and adapt print files with credit to "Stareo" and a link to <https://github.com/Mementoria/stareo>, but not commercially, and adaptations must keep the same license.
- **Files made by others** keep their own license:
  - `models/3DBenchy.stl` is [#3DBenchy](https://www.3dbenchy.com/) by Creative Tools, dedicated to the public domain under [CC0 1.0](https://www.3dbenchy.com/license/).
  - `python/src/stareo/data/x2d-project-settings.json` holds the printer settings saved with the Sunset Benchy listing, published on 23 September 2026: mostly Bambu Lab's stock X2D printer, process and PLA filament presets from Bambu Studio, with nine process settings changed for the listing (`REUSE.toml` lists them) and the project's own filament colors. It keeps Bambu Studio's license, the [GNU AGPL 3.0](https://www.gnu.org/licenses/agpl-3.0.html). Every Bambu Studio project 3MF the Python reference writes saves these settings in full as `Metadata/project_settings.config`, unchanged in the Sunset Benchy project and with the real-model Benchy's changes in the others, and they keep that license there.
- `REUSE.toml` gives the license for every file, following the [REUSE specification](https://reuse.software/). If this summary and `REUSE.toml` ever disagree, `REUSE.toml` is correct. The full license texts are in `LICENSES/`.

These licenses cover the files in this repository and any print files attached to its GitHub Releases. They don't restrict stereograms you make from your own models with the web app or the customizer.

None of these licenses grants any rights to the Stareo name or logo. If you publish a fork or a remix, please give it a name and logo of its own.

Stareo is an independent project. It is not affiliated with or endorsed by Bambu Lab (MakerWorld, Bambu Studio), Creative Tools (#3DBenchy), E3D (V6 nozzle), the OpenSCAD project or HueForge. Their names are used only to identify their products, and any trademarks belong to their owners.

## Documentation

- [Design](docs/design.md): how the web app, the customizer and the Python reference fit together, and the roadmap.
- [Atlas format](docs/atlas-format.md): the SVG that carries a stereogram from the web app to the customizer.
- [Customizer](customizer/README.md): its files, and how to try it and run its tests and checks.
- [Platform check](docs/platform-check.md): the manual test of the customizer on MakerWorld.
- Printed designs: the [sphere](docs/prints/sphere.md), the [spiral](docs/prints/spiral.md), the [real-model Benchy](docs/prints/benchy-model.md) and the [Sunset Benchy](docs/prints/sunset-benchy.md).
- Not printed yet: the [nozzle with a curl of filament](docs/prints/nozzle.md).
- [Smooth-depth research](docs/research/smooth-depth.md) and the [experiment history](docs/history.md).

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to contribute, and [SECURITY.md](SECURITY.md) for how to report a security problem.
