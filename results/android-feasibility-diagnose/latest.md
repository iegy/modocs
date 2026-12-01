# android-feasibility-diagnose

- status: **success**
- commit: 008c59d5ce1cb06d085d3c3b77cafdc01e49c1ee
- run: https://github.com/iegy/modocs/actions/runs/46556984312
- finished (UTC): 2026-12-01T02:10:52Z
- runner: Linux/X64, 4 cpu, 15 GB RAM, free disk: 89G

## log (last 400 lines)
```
checking formula logger... no
checking whether to keep the system awake/prevent it from going into sleep/standby... no
configure: setting up the build environment variables...
configure: creating ./config.status
config.status: creating config_host_lang.mk
config.status: creating Makefile
config.status: creating bin/bffvalidator.sh
config.status: creating bin/odfvalidator.sh
config.status: creating bin/officeotron.sh
config.status: creating bin/verapdf.sh
config.status: creating instsetoo_native/util/openoffice.lst
config.status: creating sysui/desktop/macosx/Info.plist
config.status: creating sysui/desktop/macosx/LaunchConstraint.plist
config.status: creating hardened_runtime.xcent
config.status: creating lo.xcent
config.status: creating extensions/source/macosx/quicklookpreview/appex/Info.plist
config.status: creating extensions/source/macosx/quicklookthumbnail/appex/Info.plist
config.status: creating config_host.mk
config.status: creating vs-code.code-workspace.template
config.status: creating config_host/config_probes.h
config.status: creating config_host/config_afdko.h
config.status: creating config_host/config_buildconfig.h
config.status: creating config_host/config_clang.h
config.status: creating config_host/config_cpdb.h
config.status: creating config_host/config_crypto.h
config.status: creating config_host/config_cups.h
config.status: creating config_host/config_eot.h
config.status: creating config_host/config_cairo_rgba.h
config.status: creating config_host/config_collab.h
config.status: creating config_host/config_cxxabi.h
config.status: creating config_host/config_dbus.h
config.status: creating config_host/config_emscripten.h
config.status: creating config_host/config_features.h
config.status: creating config_host/config_feature_desktop.h
config.status: creating config_host/config_feature_opencl.h
config.status: creating config_host/config_folders.h
config.status: creating config_host/config_fonts.h
config.status: creating config_host/config_fuzzers.h
config.status: creating config_host/config_gio.h
config.status: creating config_host/config_global.h
config.status: creating config_host/config_java.h
config.status: creating config_host/config_langs.h
config.status: creating config_host/config_lgpl.h
config.status: creating config_host/config_libcxx.h
config.status: creating config_host/config_liblangtag.h
config.status: creating config_host/config_locales.h
config.status: creating config_host/config_mpl.h
config.status: creating config_host/config_oox.h
config.status: creating config_host/config_options.h
config.status: creating config_host/config_options_calc.h
config.status: creating config_host/config_zxing.h
config.status: creating config_host/config_skia.h
config.status: creating config_host/config_srcdir.h
config.status: creating config_host/config_typesizes.h
config.status: creating config_host/config_validation.h
config.status: creating config_host/config_vendor.h
config.status: creating config_host/config_vclplug.h
config.status: creating config_host/config_version.h
config.status: creating config_host/config_pdfimport.h
config.status: creating config_host/config_python.h
config.status: creating config_host/config_writerperfect.h
config.status: creating config_host/config_wasm_strip.h
config.status: creating solenv/lockfile/autoconf.h
****************************************************************************

To show information on various make targets and make flags, run:
/usr/bin/make help

To just build, run:
/usr/bin/make

BUILD / cross-toolset config, repeated (config.Build.warn)
*************************************
* WARNING : OpenSSL has been disabled. No code compiled here will make use of it but system libraries may create indirect dependencies

HOST config (config.warn)
*************************************
* WARNING : --with-lang is not supported without the translations repo checked out at /home/runner/work/modocs/modocs/collabora-office/engine/translations; falling back to en-US
== CROSS_COMPILING / build platform vars
== Makefile targets mentioning tools/cross
Makefile:331:cross-toolset: bootstrap fetch install-gdb-printers
Makefile.in:331:cross-toolset: bootstrap fetch install-gdb-printers
== make help
make -j 4 -l 4 -rs -f /home/runner/work/modocs/modocs/collabora-office/engine/Makefile.gbuild help
NAME
       gbuild - GNU make based build system for LibreOffice

SYNOPSIS
       make [ -f makefile ] [ options ] [ variable=value ... ] [ targets ] ...

IMPORTANT OPTIONS
       -s Silent operation; do not print the commands as they are executed.

       -n Print the commands that would be executed, but do not execute them.
       -k Continue as much as possible after an error.

       -j Specifies the number of jobs (commands) to run simultaneously.
       -l Specifies that no new jobs (commands) should be started if there are
          others jobs running and the load average is at least load.

       -t Touch files (mark them up to date without really changing them)
          instead of running their commands.
       -W Pretend that the target file has just been modified.
       -o Do not remake the file file even if it is older than its
          dependencies, and do not remake anything on account of changes in file.

       -p Print the data base (rules and variable values) that results from
          reading the makefiles.
       --debug=b debug make run, see GNU make man page for details

       (descriptions from GNU make man page)

AVAILABLE TARGETS
       build                build product (default goal)
       clean                remove all generated files
       debugrun             starts the INSTDIR instance and allows tests to
                            be run against it. You can provide additional
                            arguments to soffice.bin using the gb_DBGARGS
                            variable.

       check                run unit tests and if in toplevel subsequentcheck
       unitcheck            run unit tests
       slowcheck            run slow unit tests
       screenshot           create all screenshots
       coverage             run coverage tests
       subsequentcheck      run system tests (requires full installation)
       perfcheck            run performance/callgrind unit tests
       uicheck              run UI tests

       You can set gb_SUPPRESS_TESTS to just build but not run the tests.

       build-l10n-only      builds translation files for the build products
       build-non-l10n-only  builds the product without the localization files
       translations         extract .pot files to workdir/pot
       pot                  the same as translations
       l10n                 update the po files under translations/source
                            with freshly extracted pot files

       packageinfo          generates package information for distros
       dump-deps-png        creates dependency diagrams in PNG format
                            NOTE: needs graphviz to work
       showmodules          shows all registered modules

== workdir layout
ls: cannot access 'workdir*': No such file or directory
UnoControls/
android/
animations/
autom4te.cache/
avmedia/
== config vars (all config*.mk)
config_host.mk:46:export BUILD_PLATFORM=x86_64-pc-linux-gnu
config_host.mk:88:export CPUNAME=AARCH64
config_host.mk:90:export CROSS_COMPILING=TRUE
config_host.mk:288:export HOST_PLATFORM=aarch64-unknown-linux-android
config_host.mk:304:export INSTDIR=/home/runner/work/modocs/modocs/collabora-office/engine/instdir
config_host.mk:305:export INSTDIR_FOR_BUILD=/home/runner/work/modocs/modocs/collabora-office/engine/instdir
config_host.mk:457:export OS=ANDROID
config_host.mk:528:export SRCDIR=/home/runner/work/modocs/modocs/collabora-office/engine
config_host.mk:656:export WORKDIR=/home/runner/work/modocs/modocs/collabora-office/engine/workdir
config_host.mk:657:export WORKDIR_FOR_BUILD=/home/runner/work/modocs/modocs/collabora-office/engine/workdir
config_build.mk:46:export BUILD_PLATFORM=x86_64-pc-linux-gnu
config_build.mk:88:export CPUNAME=X86_64
config_build.mk:90:export CROSS_COMPILING=
config_build.mk:288:export HOST_PLATFORM=x86_64-pc-linux-gnu
config_build.mk:304:export INSTDIR=/home/runner/work/modocs/modocs/collabora-office/engine/instdir_for_build
config_build.mk:305:export INSTDIR_FOR_BUILD=/home/runner/work/modocs/modocs/collabora-office/engine/instdir_for_build
config_build.mk:457:export OS=LINUX
config_build.mk:528:export SRCDIR=/home/runner/work/modocs/modocs/collabora-office/engine
config_build.mk:656:export WORKDIR=/home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build
config_build.mk:657:export WORKDIR_FOR_BUILD=/home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build
config_build.mk
config_build_lang.mk
config_host.mk
config_host_lang.mk
== who defines concat-deps
solenv/Executable_concat-deps.mk:10:$(eval $(call gb_Executable_Executable,concat-deps))
solenv/Executable_concat-deps.mk:12:$(eval $(call gb_Executable_add_exception_objects,concat-deps,\
solenv/Executable_concat-deps.mk:13:	solenv/bin/concat-deps, $(gb_COMPILEROPTFLAGS) \
solenv/Module_solenv.mk:13:	Executable_concat-deps \
solenv/gbuild/LinkTarget.mk:268:# concat-deps as PHONY
solenv/gbuild/LinkTarget.mk:737:	$(call gb_Executable_get_command,concat-deps) $${RESPONSEFILE} > $(1)) && \
solenv/gbuild/LinkTarget.mk:804:		$(if $(findstring concat-deps,$(2)),,
solenv/gbuild/LinkTarget.mk:817:$(call gb_LinkTarget_get_dep_target,%) : $(call gb_Executable_get_runtime_dependencies,concat-deps)
solenv/gbuild/PrecompiledHeaders.mk:61:# despite this being only one .d file, need to run concat-deps on it to
solenv/gbuild/PrecompiledHeaders.mk:72:		$$(call gb_Executable_get_command,concat-deps) $$$${RESPONSEFILE} \
solenv/gbuild/TargetLocations.mk:192:# NOTE: the .done target is hardcoded in solenv/bin/concat-deps.c !
== README.cross (first 120 lines)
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
== try cross-toolset (time-boxed 40m)
[build LNK] Library/libbootstraplo.so
[build DEP] LNK:Library/libintrospectionlo.so.d
[build LNK] Library/libintrospectionlo.so
[build DEP] LNK:Library/libinvocadaptlo.so.d
[build LNK] Library/libinvocadaptlo.so
[build DEP] LNK:Library/libinvocationlo.so.d
[build LNK] Library/libinvocationlo.so
[build DEP] LNK:Library/libnamingservicelo.so.d
[build LNK] Library/libnamingservicelo.so
[build DEP] LNK:Library/libproxyfaclo.so.d
[build LNK] Library/libproxyfaclo.so
[build DEP] LNK:Library/libreflectionlo.so.d
[build LNK] Library/libreflectionlo.so
[build DEP] LNK:Library/libstocserviceslo.so.d
[build LNK] Library/libstocserviceslo.so
[build DEP] LNK:Executable/saxparser.d
[build LNK] Executable/saxparser
[build CXX] idl/source/cmptools/hash.cxx
[build CXX] idl/source/cmptools/lex.cxx
[build CXX] idl/source/objects/basobj.cxx
[build CXX] idl/source/objects/bastype.cxx
[build CXX] idl/source/objects/module.cxx
[build CXX] idl/source/objects/object.cxx
[build CXX] idl/source/objects/slot.cxx
[build CXX] idl/source/objects/types.cxx
[build CXX] idl/source/prj/command.cxx
[build CXX] idl/source/prj/database.cxx
[build CXX] idl/source/prj/globals.cxx
[build CXX] idl/source/prj/svidl.cxx
[build CXX] idl/source/prj/parser.cxx
[build DEP] LNK:Library/libcomphelper.so.d
[build LNK] Library/libcomphelper.so
[build CMP] binaryurp/source/binaryurp
[build CMP] io/source/io
[build CMP] remotebridges/source/unourl_resolver/uuresolver
[build CMP] stoc/util/bootstrap
[build CMP] stoc/source/inspect/introspection
[build CMP] stoc/source/invocation_adapterfactory/invocadapt
[build CMP] stoc/source/invocation/invocation
[build CMP] stoc/source/namingservice/namingservice
[build CMP] stoc/source/proxy_factory/proxyfac
[build CMP] stoc/source/corereflection/reflection
[build CMP] stoc/util/stocservices
[build CMP] comphelper/util/comphelp
[build RDB] ure/services
[build DEP] LNK:Library/libbasegfxlo.so.d
[build LNK] Library/libbasegfxlo.so
[build DEP] LNK:Library/libtllo.so.d
[build LNK] Library/libtllo.so
[build DEP] LNK:Library/libsaxlo.so.d
[build LNK] Library/libsaxlo.so
[build CMP] sax/source/expatwrap/expwrap
[build RDB] saxparser
[build DEP] LNK:Executable/svidl.d
[build LNK] Executable/svidl
[build ALL] loaded tools: /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/bestreversemap.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/cfgex.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/cpp.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/cppumaker.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/gencoll_rule.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/genconv_dict.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/genindex_data.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/helpex.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/idxdict.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/javamaker.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/lockfile.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/makedepend.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/propex.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/saxparser.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/svidl.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/treex.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/ulfex.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/unoidl-check.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/unoidl-write.run /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Executable/xrmex.run  / /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Package/libxml2.filelist /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/Package/libxslt.filelist /home/runner/work/modocs/modocs/collabora-office/engine/instdir_for_build/program/unorc /home/runner/work/modocs/modocs/collabora-office/engine/workdir_for_build/ExternalProject/zxcvbn-c.done 

real	10m7.575s
user	13m47.235s
sys	2m31.407s
== binaries produced
./workdir_for_build/LinkTarget/Executable/unoidl-write
./workdir_for_build/LinkTarget/Executable/svidl
./workdir_for_build/LinkTarget/Executable/concat-deps
./workdir_for_build/Headers/Executable/unoidl-write
./workdir_for_build/Headers/Executable/svidl
./workdir_for_build/Headers/Executable/concat-deps
workdir:
Executable
download

workdir_for_build:
AsmObject
CObject
ComponentTarget
CustomTarget
CxxObject
Dep
Executable
ExternalProject
GenCObject
GenCxxObject
Headers
LexTarget
LinkTarget
Misc
Package
== README mentions
Filesystem      Size  Used Avail Use% Mounted on
/dev/root       145G   56G   89G  39% /
stage=diagnose rev=d99c9ebd557bebc1055c48d4955073bcfda87e67
```
