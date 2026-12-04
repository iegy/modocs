# Packaged B2 freeze investigation

The [desktop archive](https://github.com/iegy/modocs/actions/runs/47357884854/artifacts/15855105073) matches SHA-256 `b758abfe84356f53d36f8b337891aabb4f7004e679adb2461b90628fe142f448`. Both packages used the archived manifest. Portable completed the mixed suite and its saved pane freezes B2 on both axes. Installed saved B1 with xSplit=1 and ySplit=0. Its packaged test failed on the required B2 assertion. The staged workbook for the same source passed.

The test sent Right and Down immediately before opening the formatting menu, without observing the active cell. The next harness waits for the controller to confirm B2 before clicking Freeze. It retains all live state and serialization assertions. The corrected package must still pass both distributions.

[Mohammed Hussein | iegy.net](https://iegy.net)
