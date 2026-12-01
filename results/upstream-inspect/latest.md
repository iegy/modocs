# upstream-inspect

- status: **success**
- commit: 5c822727744585ff49d88d26476c775b45ba08ab
- run: https://github.com/iegy/modocs/actions/runs/46561397834
- finished (UTC): 2026-12-01T02:33:37Z
- runner: Linux/X64, 4 cpu, 15 GB RAM, free disk: 85G

## log (last 400 lines)
```
For a localized (translated) user interface, also clone the translations repository into `engine/translations` (you are now inside `engine/`); the engine's `--with-lang` picks up the `.po` files from there:

```bash
git clone https://gerrit.collaboraoffice.com/translations translations
```

If you already have the monorepo cloned for another job, you may [use git worktrees to speed up this step](https://git-scm.com/docs/git-worktree).

### Configure

Decide what architecture you are going to build for. This will depend on your
android device's ABI. We support building for armeabi-v7a, arm64-v8a, x86 and
x86_64.

If you're not sure what your phone's architecture is, you can either research
online or use adb to get a list of valid architectures

    $ adb shell getprop ro.product.cpu.abilist
    arm64-v8a,armeabi-v7a,armeabi

Create a file called `autogen.input` in the `engine/` directory with the
following content:

    --with-android-ndk=/home/$USER/Android/Sdk/ndk/29.0.14206865
    --with-android-sdk=/home/$USER/Android/Sdk
    --enable-sal-log
    --enable-dbgutil

On macOS the SDK lives under `/Users/$USER/Library/Android/sdk`, and the
engine build needs the make and pkg-config from Homebrew named in the
file, the same way as in `macos/README.md`:

    GNUMAKE=gmake
    PKG_CONFIG=/opt/homebrew/bin/pkg-config
    PKG_CONFIG_FOR_BUILD=/opt/homebrew/bin/pkg-config
--- android/README.md
<!-- build-doc-start -->
# Build the Android app

These instructions build the Collabora Office app for Android. The native parts are built on Linux or macOS; you build the engine first, then the app, from the same monorepo.

## Requirements

* **A computer running Linux or macOS.** The native parts of the Android app cannot currently be built on Windows. On macOS, install the build tools listed in the macOS build instructions (`macos/README.md`) first.
* **The Android platform tools, including a compatible NDK.** The engine needs NDK 27 or later, and versions up to 30 have been used successfully. The app build uses the NDK version named in `android/app/build.gradle`, so install that one as well.
* **An Android or ChromeOS device, or a simulator.** The app can run in a simulator, though some bugs may appear in a simulator but not on a physical device or vice versa — if you can, build and run on a physical device. [Connect the device or simulator to your computer using adb](https://developer.android.com/tools/adb#Enabling).

## Clone the monorepo

All the source code now lives in a single Gerrit monorepo; the former Collabora Office core is the `engine/` subdirectory of the `online` repo, so there is no separate repository to clone any more. Code review happens on [Gerrit](https://gerrit.collaboraoffice.com/), not GitHub pull requests; see the [first contribution guide](https://forum.collaboraonline.com/t/your-first-pull-request/41) for the full workflow.

Collabora Online is hosted on Gerrit as a single monorepo: all the source code lives in one repository, with the former Collabora Office core under `engine/`.

For an anonymous read-only clone (no account needed):
```bash
git clone https://gerrit.collaboraoffice.com/online collabora-office
```

If you have a Gerrit account and plan to push changes for review, clone over SSH instead:
```bash
git clone ssh://YOUR_USERNAME@gerrit.collaboraoffice.com:29418/online collabora-office
```

See the [first contribution guide](https://forum.collaboraonline.com/t/your-first-pull-request/41) for the full Gerrit workflow (SSH key, `commit-msg` hook, pushing to `refs/for/main`).

Switch to the local clone's directory:
```bash
cd collabora-office
```

## Build the engine

The engine lives under `engine/` inside the monorepo - that is where you do the engine build:

The former Collabora Office core lives inside the `online` monorepo under `engine/`, so a separate clone is no longer needed. If you have not cloned the monorepo yet, run the `clone-online` step above first. Then move into the engine tree:

```bash
cd engine
git checkout main
```

For a localized (translated) user interface, also clone the translations repository into `engine/translations` (you are now inside `engine/`); the engine's `--with-lang` picks up the `.po` files from there:

```bash
git clone https://gerrit.collaboraoffice.com/translations translations
```

If you already have the monorepo cloned for another job, you may [use git worktrees to speed up this step](https://git-scm.com/docs/git-worktree).

### Configure

Decide what architecture you are going to build for. This will depend on your
android device's ABI. We support building for armeabi-v7a, arm64-v8a, x86 and
x86_64.

If you're not sure what your phone's architecture is, you can either research
online or use adb to get a list of valid architectures

    $ adb shell getprop ro.product.cpu.abilist
    arm64-v8a,armeabi-v7a,armeabi

Create a file called `autogen.input` in the `engine/` directory with the
following content:

    --with-android-ndk=/home/$USER/Android/Sdk/ndk/29.0.14206865
    --with-android-sdk=/home/$USER/Android/Sdk
    --enable-sal-log
    --enable-dbgutil

On macOS the SDK lives under `/Users/$USER/Library/Android/sdk`, and the
engine build needs the make and pkg-config from Homebrew named in the
file, the same way as in `macos/README.md`:

    GNUMAKE=gmake
    PKG_CONFIG=/opt/homebrew/bin/pkg-config
    PKG_CONFIG_FOR_BUILD=/opt/homebrew/bin/pkg-config
== distro configs
CPAndroid.conf
CPAndroidAarch64.conf
CPAndroidCommon.conf
CPAndroidX86.conf
CPAndroidX86_64.conf

--host=aarch64-linux-android
INCLUDE:CPAndroidCommon
== README.cross
Cross-compiling Collabora Office
********************************

Cross-compilation works, to various degree, to the following
platforms: iOS, Android, and Raspbian.

Note that this document has not been updated very often, and not
everything here necessarily is true any more.


General
-------

In GNU Autoconf terminology, "build" is the platform on which you are
running a build of some software and "host" is the platform on which
the software you are building will run. Only in the specific case of
building compilers and other programming tools is the term "target"
used to indicate the platform for which the tools your are building
will produce code. As Collabora Office is not a compiler, the "target" term
should not be used in the context of cross-compilation.

(For a case where all three of "build", "host" and "target" are
different: consider a gcc cross-compiler running on Windows, producing
code for Android, where the cross-compiler itself was built on
Linux. (This is a real case.) An interesting tidbit is that such
configurations are called "Canadian Cross".)

Even though the Collabora Office build mechanism is highly unorthodox, the
configure script takes the normal --build and --host options like any
GNU Autoconf -based configure script. To cross-compile, you basically
need just to specify a suitable --host option and things should work
out nicely. In practice, many details need to be handled. See examples
below.

Note that in the case of Collabora Office, it is uncommon to run the
configure script directly. Normally one uses the autogen.sh script.
The autogen.sh script reads command-line options from file called
autogen.input if it exists. The typical way of working is to keep
the configure parameters in that file and edit it as needed.


What is so hard, then?
----------------------

Despite the fact that the configure script takes normal --build and
--host options, that is just the beginning. It was necessary to
separate tests for "host" and "build" platforms in the configure
script. See the git log for details. And the reasonably "standard"
configure.in is just the top level; when we get down to the actual
makefilery used to build the bits of Collabora Office, it gets much worse.


iOS
***

iOS is the operating system on Apple's mobile devices. Clearly for a
device like the iPad it would not be acceptable to run a normal
Collabora Office application with overlapping windows and mouse-oriented
GUI widgets.

It makes sense to use only a part of Collabora Office's code for iOS. Lots
of the GUI-oriented code should be left out. iOS apps that want to use
the applicable Collabora Office code will handle all their GUI in a
platform-dependent manner. How well it will be possible to do such a
split remains to be seen.

Obviously we want it to be possible to eventually distribute apps
using Collabora Office code through the App Store. Technically, one
important special aspect of iOS is that apps in the App Store are not
allowed to load own dynamic libraries. (System libraries are used in
the form of dynamic libraries, just like on macOS, of which iOS is
a variant.)

Thus all the libraries in Collabora Office that normally are shared
libraries (DLLs on Windows, shared objects (.so) on Linux, dynamic
libraries on macOS (.dylib)) must be built as static archives
instead. This has some interesting consequences for how UNO is
implemented and used.

An iOS app is a "bundle" that contains a single executable. In an app
using Collabora Office code, that executable then contains the necessary
Collabora Office libraries and UNO components statically linked.

The Apple tool-chain for iOS cross-building is available only for OS
X. In order to be able to run and debug an app on an actual device
(and not just the iOS Simulator) you need to be registered in the iOS
Developer Program.

Here is an autogen.input for iOS (device) using Xcode 4.6, on macOS 10.8:

--build=i386-apple-darwin10.7.0
--host=arm-apple-darwin10
--enable-dbgutil
--enable-debug
--enable-werror

For the iOS Simulator, but note that building for the simulator is
broken at the moment (July 2014):

--build=i386-apple-darwin10.7.0
--host=arm-apple-darwin10
--enable-ios-simulator
--enable-dbgutil
--enable-debug
--enable-werror

You will have to install autoconf and automake yourself before running
autogen.sh. They are no longer included in Xcode 4.3 and later (not
even in the add-on "command line tools").

The -mmacosx-version-min=10.7 is necessary when building for the iOS
simulator to avoid clang replacing simple calls to fprintf with calls
to fwrite$UNIX2003 which Xcode then warns that doesn't exist on iOS.


Android
*******

From a technical point of view the core Android OS (the kernel) is
Linux, but everything else is different. Unlike iOS, an Android app
can use shared objects just fine, so that aspect of UNO doesn't need
special handling. Except that there is a silly low limit in the
Android dynamic linker on the number of libraries you can dlopen. This
is a limitation in user-level (but system-provided and not really
replaceable) code, not the kernel.

Thus, just like for iOS, also for Android the Collabora Office libraries
and UNO components are built as static archives. For Android, those
static archives, and any app-specific native code, are linked into one
single app-specific shared library, called liblo-native-code.so.

For the GUI, the same holds as said above for iOS. The GUI layer needs
to be platform-specific, written in Java.

Android cross-compilation work has been done mainly on Linux (openSUSE
in particular). Earlier also cross-compiling from macOS was tried. The
Android cross-compilation tool-chain (the "Native Development Kit", or
NDK) is available for Linux, macOS and Windows, but trying to
cross-compile Collabora Office from Windows will probably drive you insane.

You will also need the Android SDK as full "make" also builds a couple
of Android apps where the upper layer is written in Java.

Use the "android" tool from the SDK to install the SDK Tools, SDK
Platform Tools, the API 15 SDK Platform and the Android Support
Library. If you want to run the Android apps in the emulator, you of
course need an appropriate system image for that.

Here is an autogen.input for Android on ARM when cross-compiling
from Linux:

--enable-dbgutil
--enable-werror
--with-distro=CPAndroid
--with-android-sdk=/path/to/android/sdk
--with-android-ndk=/path/to/android/sdk/ndk/version

And here is an (quite old) autogen.input for Android on X86:

--with-android-ndk=/path/to/android-ndk-r8b
--with-android-ndk-toolchain-version=4.6
--with-android-sdk=/path/to/android-sdk-linux
--build=i586-suse-linux
--enable-ccache
--with-distro=CPAndroidX86

NB: If you happen to upgrade to Android SDK Tools 23, and the build (using
'make verbose=t android') fails for you with:

       [dx] UNEXPECTED TOP-LEVEL EXCEPTION:
       [dx] java.io.FileNotFoundException: /local/path/to/android-sdk-linux/tools/support/annotations.jar (no such file or directory)

you need to copy the annotations.jar from an older sdk; like

wget 'http://dl-ssl.google.com/android/repository/tools_r22.6.2-linux.zip'
unzip tools_r22.6.2-linux.zip
cp tools/support/annotations.jar <android-sdk-linux>/tools/support/

Raspbian
********

In theory, this should work also for another Linux, it does not need to be Raspbian.
But this cross-compilation work is tested from Debian and openSUSE to Raspbian.

You will need headers, pkg-config files and libraries from a Raspbian
system to build against. Available at
https://gerrit.collaboraoffice.com/extern/ . Look for the latest
raspbian-root-*.tar.gz . For instance:

$ wget https://gerrit.collaboraoffice.com/extern/raspbian-root-20140120.tar.gz
$ mkdir raspbian-root
$ cd raspbian-root
$ tar -xf raspbian-root-20140120.tar.gz

You can build cross-compiler yourself or get the executables here:
$ git clone git://github.com/raspberrypi/tools

tools/arm-bcm2708/gcc-linaro-arm-linux-gnueabihf-raspbian is known to work.

Then create pkg-config wrapper, something like:
== who builds concat-deps / unoidl-write / svidl
engine/Repository.mk:30:	concat-deps \
engine/Repository.mk:58:	svidl \
engine/Repository.mk:90:	unoidl-write \
engine/solenv/Executable_concat-deps.mk:10:$(eval $(call gb_Executable_Executable,concat-deps))
engine/solenv/Executable_concat-deps.mk:12:$(eval $(call gb_Executable_add_exception_objects,concat-deps,\
engine/solenv/Executable_concat-deps.mk:13:	solenv/bin/concat-deps, $(gb_COMPILEROPTFLAGS) \
engine/solenv/Module_solenv.mk:13:	Executable_concat-deps \
engine/solenv/README.md:10:        - `concat-deps*`
engine/solenv/bin/concat-deps.cxx:690:       alone. Read that JSON when it is there. An older concat-deps opens only
engine/solenv/bin/concat-deps.cxx:723:            std::cerr << "concat-deps: could not convert JSON dependencies in " << fn << '\n';
engine/solenv/bin/concat-deps.cxx:731:           stale concat-deps rebuild the object rather than trust a list it
engine/solenv/bin/concat-deps.cxx:858:static void usage(void) { std::cerr << "Usage: concat-deps <file that contains dep_files>\n"; }
engine/solenv/doc/gbuild/solenv/gbuild/sdi.mk:33:            /// The command to execute svidl.
engine/solenv/doc/gbuild/solenv/gbuild/sdi.mk:35:            /// The target on with to depend to make sure the svidl executable is available.
engine/solenv/doc/gbuild/solenv/gbuild/sdi.mk:37:            /// The target on with to depend to make sure the auxiliary files (libraries etc.) for the svidl executable are available.
engine/solenv/gbuild/LinkTarget.mk:268:# concat-deps as PHONY
engine/solenv/gbuild/LinkTarget.mk:737:	$(call gb_Executable_get_command,concat-deps) $${RESPONSEFILE} > $(1)) && \
engine/solenv/gbuild/LinkTarget.mk:804:		$(if $(findstring concat-deps,$(2)),,
engine/solenv/gbuild/LinkTarget.mk:817:$(call gb_LinkTarget_get_dep_target,%) : $(call gb_Executable_get_runtime_dependencies,concat-deps)
engine/solenv/gbuild/LinkTarget.mk:1284:	svidl \
engine/solenv/gbuild/LinkTarget.mk:1286:	unoidl-write \
engine/solenv/gbuild/LinkTarget.mk:1865:# add SDI (svidl) headers
engine/solenv/gbuild/PrecompiledHeaders.mk:61:# despite this being only one .d file, need to run concat-deps on it to
engine/solenv/gbuild/PrecompiledHeaders.mk:72:		$$(call gb_Executable_get_command,concat-deps) $$$${RESPONSEFILE} \
engine/solenv/gbuild/SdiTarget.mk:21:gb_SdiTarget_SVIDLDEPS := $(call gb_Executable_get_runtime_dependencies,svidl)
engine/solenv/gbuild/SdiTarget.mk:22:gb_SdiTarget_SVIDLCOMMAND := $(call gb_Executable_get_command,svidl)
engine/solenv/gbuild/TargetLocations.mk:192:# NOTE: the .done target is hardcoded in solenv/bin/concat-deps.c !
engine/solenv/gbuild/UnoApiTarget.mk:22:gb_UnoApiTarget_UNOIDLWRITEDEPS := $(call gb_Executable_get_runtime_dependencies,unoidl-write)
engine/solenv/gbuild/UnoApiTarget.mk:23:gb_UnoApiTarget_UNOIDLWRITECOMMAND := $(call gb_Executable_get_command,unoidl-write)
engine/solenv/gbuild/extensions/pre_BuildTools.mk:30:		svidl \
== cross-toolset / for_build refs
engine/Makefile.in:135:$(1).allbuild $(1).buildall: bootstrap fetch $(if $(CROSS_COMPILING),cross-toolset)
engine/Makefile.in:138:$(1).allcheck $(1).checkall: bootstrap fetch $(if $(CROSS_COMPILING),cross-toolset)
engine/Makefile.in:232:ifneq ($(CROSS_COMPILING),)
engine/Makefile.in:233:	rm -fr $(INSTDIR_FOR_BUILD)
engine/Makefile.in:234:	rm -fr $(WORKDIR_FOR_BUILD)
engine/Makefile.in:320:build: bootstrap fetch $(if $(CROSS_COMPILING),cross-toolset,install-gdb-printers)
engine/Makefile.in:331:cross-toolset: bootstrap fetch install-gdb-printers
engine/Makefile.in:340:ifneq ($(INSTDIR_FOR_BUILD),$(INSTDIR))
engine/Makefile.in:341:	mkdir -p $(INSTDIR_FOR_BUILD)
engine/Makefile.in:342:	$(SRCDIR)/solenv/bin/install-gdb-printers -a $(INSTDIR_FOR_BUILD) -c
engine/Makefile.in:388:ifeq ($(OS_FOR_BUILD),WNT)
engine/Makefile.in:513:$(1)-ide-integration: gbuildtojson $(if $(filter MACOSX,$(OS_FOR_BUILD)),python3.allbuild)
engine/Makefile.in:515:		$(if $(filter MACOSX,$(OS_FOR_BUILD)),PATH="$(INSTROOT_FOR_BUILD)/Frameworks/LibreOfficePython.framework/Versions/Current/bin:$(PATH)") \
engine/Makefile.in:516:		$(if $(filter WNT,$(OS_FOR_BUILD)$(PYTHON_FOR_BUILD)),$(INSTROOT_FOR_BUILD)/program/python.exe) \
engine/configure.ac:307:WARNINGS_FILE_FOR_BUILD=config.Build.warn
engine/configure.ac:308:rm -f "$WARNINGS_FILE" "$WARNINGS_FILE_FOR_BUILD"
engine/configure.ac:1107:    if test "$CROSS_COMPILING" = TRUE; then
engine/configure.ac:3890:    export CROSS_COMPILING=TRUE
engine/configure.ac:3928:    CROSS_COMPILING=
engine/configure.ac:3931:AC_SUBST(CROSS_COMPILING)
engine/configure.ac:5931:m4_pattern_allow([PKG_CONFIG_FOR_BUILD])
engine/configure.ac:5932:m4_pattern_allow([PKG_CONFIG_PATH_FOR_BUILD])
engine/configure.ac:5976:    if test -n "$CC_FOR_BUILD"; then
engine/configure.ac:5977:        export CC="$CC_FOR_BUILD"
engine/configure.ac:5980:    if test -n "$CXX_FOR_BUILD"; then
engine/configure.ac:5981:        export CXX="$CXX_FOR_BUILD"
engine/configure.ac:5984:    test -n "$PKG_CONFIG_FOR_BUILD" && export PKG_CONFIG="$PKG_CONFIG_FOR_BUILD"
engine/configure.ac:5985:    test -n "$PKG_CONFIG_PATH_FOR_BUILD" && export PKG_CONFIG_PATH="$PKG_CONFIG_PATH_FOR_BUILD"
engine/configure.ac:5988:    # Handle host configuration, which affects the cross-toolset too
engine/configure.ac:5993:    # While we don't need scripting support, we don't have a PYTHON_FOR_BUILD Java equivalent, so must enable scripting for Java
engine/configure.ac:6022:    # similarly: at least skia headers need to be available in the cross-toolset
engine/configure.ac:6128:    test -f "$WARNINGS_FILE" && mv "$WARNINGS_FILE" "../$WARNINGS_FILE_FOR_BUILD"
engine/configure.ac:6130:    # all these will get a _FOR_BUILD postfix
engine/configure.ac:6131:    DIRECT_FOR_BUILD_SETTINGS="
engine/configure.ac:6172:    . ./bin/get_config_variables $DIRECT_FOR_BUILD_SETTINGS $OVERWRITING_SETTINGS $EXTRA_HANDLED_SETTINGS
engine/configure.ac:6176:    line=`echo "LO_PATH_FOR_BUILD='${BUILD_PATH}'" | sed -e 's,/CONF-FOR-BUILD,,g'`
engine/configure.ac:6179:    for V in $DIRECT_FOR_BUILD_SETTINGS; do
engine/configure.ac:6183:            line=${V}_FOR_BUILD='${'${V}_FOR_BUILD:-$VV'}'
engine/configure.ac:6202:            line="${V}_FOR_BUILD='$VV'"
engine/configure.ac:6219:    OS_FOR_BUILD="$OS"
== branches/tags
206919de7318243b33a017908c1697ff91c1cd3b	refs/heads/distro/collabora/co-26.04
```
