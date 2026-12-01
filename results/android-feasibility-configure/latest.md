# android-feasibility-configure

- status: **success**
- commit: cfbb4de4ee32fe3eb92953f850a8704026d24dfc
- run: https://github.com/iegy/modocs/actions/runs/46542730031
- finished (UTC): 2026-12-01T00:19:07Z
- runner: Linux/X64, 4 cpu, 15 GB RAM, free disk: 92G

## log (last 400 lines)
```
    checking whether to create huge library... no
    checking whether to use icerun wrapper... no
    checking MPL subset... only
    checking formula logger... no
    checking for coredumpctl... /usr/bin/coredumpctl
    checking for jq... /usr/bin/jq
    checking for systemd-escape... /usr/bin/systemd-escape
    checking for systemd-run... /usr/bin/systemd-run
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
    
    After the build has finished successfully, you can immediately run what you built using the command:
    instdir/program/soffice
    
    If you want to run the unit tests, run:
    /usr/bin/make check
    
    HOST config (config.warn)
    *************************************
    * WARNING : OpenSSL has been disabled. No code compiled here will make use of it but system libraries may create indirect dependencies
checking for BUILD platform configuration... done
checking for getopt.h... yes
checking for paths.h... yes
checking for sys/param.h... yes
checking for utime... yes
checking for utimes... yes
checking for syslog.h... yes
checking whether to turn warnings to errors... no
checking whether to have assert() failures abort even without --enable-debug... no
checking whether to use ooenv for the instdir installation... no
checking whether to enable CPDB support... no
checking whether to enable CUPS support... no
checking which fontconfig to use... internal
checking whether to include MySpell dictionaries... yes
checking whether to use dicts from external paths... no
checking whether to enable pch feature... no
checking the GNU Make version... /usr/bin/make 4.4.1
checking for --hash-style gcc linker support... no 
checking for perl... /usr/bin/perl
checking the Perl version... Perl 5
checking for required Perl modules... all modules found
checking for aarch64-linux-android-llvm-ar... /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-ar
checking for aarch64-linux-android-llvm-nm... /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-nm
checking for aarch64-linux-android-llvm-ranlib... /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-ranlib
checking for aarch64-linux-android-llvm-objdump... /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-objdump
checking for aarch64-linux-android-llvm-readelf... no
checking for aarch64-linux-android-readelf... no
checking for llvm-readelf... no
checking for readelf... readelf
checking for aarch64-linux-android-llvm-strip... /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip
checking whether the compiler supports GNU C++... yes
checking whether /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++ accepts -g... yes
checking for /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++ option to enable C++11 features... none needed
checking whether clang++ is already ccached... no
checking how to run the C++ preprocessor... /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++  -E
checking how to run the C preprocessor... /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments  -E
checking size of long... 8
checking size of short... 2
checking size of int... 4
checking size of long long... 8
checking size of double... 8
checking size of void*... 8
checking size of size_t... 8
checking alignment of short... 2
checking alignment of int... 4
checking alignment of long... 8
checking alignment of double... 8
checking whether jumbo sheets are supported... yes
checking whether to enable runtime optimizations... yes
checking for sys/sdt.h... no
checking for full RELRO linker support... yes
checking whether ccache clang supports -grecord-gcc-switches... yes
checking whether ccache clang supports -D_GLIBCXX_ASSERTIONS... yes
checking whether ccache clang supports -fstack-protector-strong... yes
checking whether ccache clang supports -fstack-clash-protection... yes
checking whether ccache clang supports -fcf-protection... no
checking whether ccache clang supports -pie... yes
checking whether ccache clang supports -mno-avx... yes
checking whether ccache clang supports atomic functions... yes
checking whether ccache clang++ defines __base_class_type_info in cxxabi.h... no
checking whether ccache clang++ defines __class_type_info in cxxabi.h... no
checking whether ccache clang++ declares __cxa_allocate_exception in cxxabi.h... yes
checking whether ccache clang++ defines __cxa_eh_globals in cxxabi.h... no
checking whether ccache clang++ defines __cxa_exception in cxxabi.h... no
checking whether ccache clang++ declares __cxa_get_globals in cxxabi.h... no
checking whether ccache clang++ declares __cxa_current_exception_type in cxxabi.h... yes
checking whether ccache clang++ declares __cxa_throw in cxxabi.h... yes
checking whether ccache clang++ defines __si_class_type_info in cxxabi.h... no
checking whether ccache clang++ defines __vmi_class_type_info in cxxabi.h... no
checking what the C++ library is... LLVM libc++
checking for gperf... /usr/bin/gperf
checking whether gperf is new enough... yes (3.3)
checking whether ccache clang++ supports C++20... yes (-std=c++20)
checking whether std::atomic can be used without link library... yes
checking whether ccache clang++ supports C++11 without Language Defect 757... yes
checking whether ccache clang++ supports -fno-sized-deallocation... yes
checking whether ccache clang++ supports C++2a constinit sorted vectors... no
checking whether ccache clang++ implements C++ DR P1155R3... yes
checking whether ccache clang++ supports C++20 std::atomic_ref... yes
checking whether ccache clang++ supports -Wdeprecated-copy-dtor... yes
checking whether /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++  can compile SSE2 intrinsics... no
checking whether /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++  can compile SSSE3 intrinsics... no
checking whether /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++  can compile SSE4.1 intrinsics... no
checking whether /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++  can compile SSE4.2 intrinsics... no
checking whether /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++  can compile AVX intrinsics... no
checking whether /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++  can compile AVX2 intrinsics... no
checking whether /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++  can compile AVX512 intrinsics... no
checking whether /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++  can compile F16C intrinsics... no
checking whether /usr/bin/ccache /usr/local/lib/android/sdk/ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++  -target aarch64-linux-android21 -no-canonical-prefixes -ffunction-sections -fdata-sections -Qunused-arguments -stdlib=libc++  can compile FMA intrinsics... no
checking if ccache clang++ has a visibility bug with class-level attributes (GCC bug 26905)... no
checking if CET endbranch is recognized... no
checking whether ccache clang++ supports -fno-enforce-eh-specs... no
checking for posix_fallocate... yes
checking whether to build the native cofficeotron validator... no
checking for Microsoft Binary File Format Validator... no
checking whether to enable EPM for packing... no
checking whether to enable fuzzers... no
checking which zlib to use... external
checking for zlib.h... yes
checking for deflate in -lz... yes
checking which zstd to use... bundled
checking which md4c to use... bundled
checking which libjpeg to use... internal, libjpeg-turbo
checking which expat to use... internal
checking which xmlsec to use... internal
checking whether to enable Embedded OpenType support... no
checking which librevenge to use... internal
checking which libodfgen to use... internal
checking which libepubgen to use... internal
checking which libwpd to use... internal
checking which libwpg to use... internal
checking which libwps to use... internal
checking which libvisio to use... internal
checking which libcdr to use... internal
checking which libmspub to use... internal
checking which libmwaw to use... internal
checking which libetonyek to use... internal
checking which libfreehand to use... internal
checking which libebook to use... internal
checking which libabw to use... internal
checking which libpagemaker to use... internal
checking which libqxp to use... internal
checking which libzmf to use... internal
checking which libstaroffice to use... internal
checking which lcms2 to use... internal
checking which freetype to use... internal
checking which libxslt to use... internal
checking which libxml to use... internal
checking for a Python interpreter with version >= 3.7... python
checking for python... /usr/bin/python
checking for python version... 3.14
checking for python platform... linux
checking for GNU default python prefix... ${prefix}
checking for GNU default python exec_prefix... ${exec_prefix}
checking for python script directory (pythondir)... ${PYTHON_PREFIX}/lib/python3.14/site-packages
checking for python extension module directory (pyexecdir)... ${PYTHON_EXEC_PREFIX}/lib/python3.14/site-packages
checking which Python to use for Pyuno... none
checking for python lxml... no, and system does not provide python development headers, gla11y will only report widget classes and ids
checking whether to build LibreLogo... no; Python disabled
checking which curl to use... internal
checking which boost to use... internal
checking which mdds to use... internal
checking which dragonbox to use... internal
checking which fast_float to use... internal
checking which frozen to use... internal
checking which libfixmath to use... internal
checking which glm to use... internal
checking which odbc headers to use... internal
checking which nss to use... internal
checking which TLS/SSL and cryptographic implementation to use... NSS
checking which sane header to use... internal
checking which icu to use... internal
checking which orcus to use... internal
checking which graphite to use... internal
checking which harfbuzz to use... internal
checking whether to use Xrender... no
checking whether to enable RandR support... no
checking for WebDAV support... no
checking whether to execute CVE tests... yes
checking whether to execute NaN payload tests... yes
checking whether to disable OpenSSL usage... no
checking which openssl to use... internal
checking whether to enable the OpenSSL backend for rtl/cipher.h... no
checking which argon2 to use... internal
checking which redland to use... internal
checking which libhunspell to use... internal
checking which zxcvbn to use... internal
checking whether to use zxing... yes
checking which libzxing to use... internal
checking whether zxing::tosvg function is available... no
checking which altlinuxhyph to use... internal
checking which mythes to use... internal
checking whether to build with the Cbc solver... yes
checking which libexttextcat to use... internal
checking which libnumbertext to use... internal
checking for uuidgen... /usr/bin/uuidgen
checking for bison... /usr/bin/bison
checking for flex... /usr/bin/flex
checking for diff... /usr/bin/diff
checking for uniq... /usr/bin/uniq
checking for patch... /usr/bin/patch
checking for gnucp... /usr/bin/gnucp
checking whether /usr/bin/gnucp is GNU cp from coreutils with preserve= support... yes
checking for zip... /usr/bin/zip
checking for unzip... /usr/bin/unzip
checking for bsdtar... no
configure: bsdtar not found - .zip tarballs will be unpacked with unzip. bsdtar unpacks them approx twice as fast.
checking for touch... /usr/bin/touch
configure: VCLplugs to be built:android
checking whether to enable DBUS support... no
checking whether to build the PDF import feature... yes
checking whether to build PDFium... yes
checking whether to build the experimental Python compute AddIn... yes
checking which OpenJPEG library to use... internal
checking which Abseil library to use... internal
checking which AFDKO to use... internal
checking whether to build Skia... no
checking whether to build Java Websocket for the UNO remote websocket client... no
checking whether to enable evolution 2 support... no
checking which themes to include... colibre
checking whether to build opens___.ttf... no
checking whether to include third-party fonts... yes
checking whether to include more Google Noto fonts... yes
checking whether and how to use Xinerama... no
checking whether to use non-standard RGBA32 cairo pixel order... yes
checking whether to use the system cairo... no
checking for meson.py... no
checking for meson... no
configure: WARNING: meson not found, using internal copy
checking for ninja... ninja
checking whether to use MSVC /analyze... no
checking whether to use system liblangtag... no
checking which libpng to use... internal
checking which libtiff to use... internal
checking which libwebp to use... internal
checking which languages to be built... en-US
configure: WARNING: --with-lang is not supported without the translations repo checked out at /home/runner/work/modocs/modocs/collabora-office/engine/translations; falling back to en-US
checking for alternative branding images directory... none
checking for 'intro' progress settings... none
checking for vendor... Collabora Productivity Limited
checking for Android package name... com.collabora.libreoffice
checking for install dirname... collaboraoffice
checking for prefix... /usr/local
checking whether to enable dependency tracking... yes
checking for number of processors to use... 4
checking for make load limit... 4 (default, one per processor)
checking whether ccache clang++ supports a working C++20 consteval... assumed no (cross compiling)
checking whether ccache clang++ supports a working C++20 std::strong_order... yes
checking whether to create unitedlibs... no
checking whether to create huge library... no
checking whether to use icerun wrapper... no
checking MPL subset... only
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
Filesystem      Size  Used Avail Use% Mounted on
/dev/root       145G   53G   92G  37% /
stage=configure rev=d99c9ebd557bebc1055c48d4955073bcfda87e67
```
