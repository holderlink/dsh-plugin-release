# dsh-plugin-release / Bundle Doctor

DSH Host plugin: preflight a plugin bundle before publishing.

![Bundle Doctor demo](docs/demo.gif)

One tool, `bundle_doctor`, checks:

- `package.json` `dsh.bundle.patch`, exports and files
- `cordis.patch.yml` rows and package name
- `index.js` syntax
- icon format/size (warns that the awesome-dsh-plugin storefront needs raster)
- locale `meta.title` / `description` / `detail`
- README and detail document
- optional public GitHub repo: visibility, age, `dsh-plugin` topic
- generates the awesome-dsh-plugin YAML entry

## Install

Copy this directory into a workspace and install it from **Plugins → Add plugin → local directory** (or `plugin_manager install_bundle`).

Requires Python 3.9+; `node` on PATH for the syntax check. Set `DOCTOR_PYTHON` if `python` is not on PATH.

## Example

```text
bundle_doctor path="D:\work\my-plugin" repo="owner/my-plugin" category="tools"
```

## License

MIT.
