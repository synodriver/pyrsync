# -*- coding: utf-8 -*-
import glob
import os
import platform
import re
import sys
import sysconfig
from collections import defaultdict

try:
    from Cython.Build import cythonize
    from Cython.Compiler.Version import version as cython_version
    from packaging.version import Version
except ImportError:
    Cython = None
from setuptools import Extension, find_packages, setup
from setuptools.command.build_ext import build_ext

BUILD_ARGS = defaultdict(lambda: ["-O3", "-g0"])
LINK_ARGS = defaultdict(lambda: [])

for compiler, args in [
    ("msvc", ["/EHsc", "/DHUNSPELL_STATIC", "/Oi", "/O2", "/Ot"]),
    ("gcc", ["-O3", "-g0"]),
    ("unix", ["-O3", "-g0"]),
]:
    BUILD_ARGS[compiler] = args

uname = platform.uname()

# Add rpath for Linux to find shared libraries in the same directory
if uname.system == "Linux":
    for compiler, args in [
        ("gcc", ["-Wl,-rpath,$ORIGIN"]),
        ("unix", ["-Wl,-rpath,$ORIGIN"]),
    ]:
        LINK_ARGS[compiler] = args
elif uname.system == "Darwin":
    # macOS uses @loader_path instead of $ORIGIN
    for compiler, args in [
        ("gcc", ["-Wl,-rpath,@loader_path"]),
        ("unix", ["-Wl,-rpath,@loader_path"]),
    ]:
        LINK_ARGS[compiler] = args


def has_option(name: str) -> bool:
    if name in sys.argv[1:]:
        sys.argv.remove(name)
        return True
    name = name.strip("-").upper()
    if os.environ.get(name, None) is not None:
        return True
    return False


class build_ext_compiler_check(build_ext):
    def run(self):
        if use_lib:
            for filename in (link_library, runtime_library):
                if not os.path.isfile(filename):
                    raise FileNotFoundError("--use-lib requires " + filename)
        super().run()
        if use_lib:
            for ext in self.extensions:
                directory = os.path.dirname(self.get_ext_fullpath(ext.name))
                for filename in glob.glob(runtime_lib_pattern):
                    self.copy_file(filename, directory)

    def build_extensions(self):
        compiler = self.compiler.compiler_type
        compile_args = BUILD_ARGS[compiler]
        link_args = LINK_ARGS[compiler]
        for ext in self.extensions:
            ext.extra_compile_args.extend(compile_args)
            ext.extra_link_args.extend(link_args)
        super().build_extensions()


c_src = ["pyrsync/backends/cython/_rsync.pyx"]
include_dirs = ["./dep/src", "./dep/src/blake2"]
extra_objects = []

use_lib: bool = has_option("--use-lib")
if use_lib:
    if uname.system == "Windows":
        link_library = "./dep/Release/rsync.lib"
        runtime_library = "./dep/Release/rsync.dll"
        runtime_lib_pattern = "./dep/Release/*.dll"
    elif uname.system == "Darwin":
        link_library = runtime_library = "./dep/librsync.dylib"
        runtime_lib_pattern = "./dep/*.dylib"
    else:
        link_library = runtime_library = "./dep/librsync.so"
        runtime_lib_pattern = "./dep/*.so*"
    extra_objects.append(link_library)
else:
    for root, dirs, files in os.walk("./dep/src"):
        for file in files:
            if file.endswith(".c") and "rdiff" not in file:
                c_src.append(os.path.join(root, file))

defined_macros = [] if use_lib else [("rsync_EXPORTS", None)]
if sysconfig.get_config_var("Py_GIL_DISABLED"):
    print("build nogil")
    defined_macros.append(
        ("Py_GIL_DISABLED", "1"),
    )  # ("CYTHON_METH_FASTCALL", "1"), ("CYTHON_VECTORCALL",  1)]

extensions = [
    Extension(
        "pyrsync.backends.cython._rsync",
        c_src,
        include_dirs=include_dirs,
        define_macros=defined_macros,
        extra_objects=extra_objects,
    ),
]


def get_dis():
    with open("README.markdown", "r", encoding="utf-8") as f:
        return f.read()


def get_version() -> str:
    path = os.path.join(
        os.path.abspath(os.path.dirname(__file__)), "pyrsync", "__init__.py"
    )
    with open(path, "r", encoding="utf-8") as f:
        data = f.read()
    result = re.findall(r"(?<=__version__ = \")\S+(?=\")", data)
    return result[0]


packages = find_packages(exclude=("test", "tests.*", "test*"))

compiler_directives = {
    "cdivision": True,
    "embedsignature": True,
    "boundscheck": False,
    "wraparound": False,
}


if Version(cython_version) >= Version("3.1.0a0"):
    compiler_directives["freethreading_compatible"] = True

setup_requires = []
install_requires = []
setup_kw = {}
if has_option("--use-cython"):
    print("building cython")
    setup_requires.append("cython")
    setup_kw["ext_modules"] = cythonize(
        extensions,
        compiler_directives=compiler_directives,
    )
if has_option("--use-cffi"):
    print("building cffi")
    setup_requires.append("cffi>=2.0.0")
    install_requires.append("cffi>=2.0.0")
    builder = "build_from_lib" if use_lib else "build_from_source"
    setup_kw["cffi_modules"] = ["pyrsync/backends/cffi/build.py:" + builder]


def main():
    version: str = get_version()

    dis = get_dis()
    setup(
        name="python-rsync",
        version=version,
        url="https://github.com/synodriver/pyrsync",
        packages=packages,
        keywords=["compress", "decompress"],
        description="python binding for librsync",
        long_description_content_type="text/markdown",
        long_description=dis,
        author="synodriver",
        author_email="diguohuangjiajinweijun@gmail.com",
        python_requires=">=3.6",
        setup_requires=setup_requires,
        install_requires=install_requires,
        license="BSD",
        classifiers=[
            "Development Status :: 4 - Beta",
            "Operating System :: OS Independent",
            "License :: OSI Approved :: BSD License",
            "Programming Language :: C",
            "Programming Language :: Cython",
            "Programming Language :: Python",
            "Programming Language :: Python :: 3.10",
            "Programming Language :: Python :: 3.11",
            "Programming Language :: Python :: 3.12",
            "Programming Language :: Python :: 3.13",
            "Programming Language :: Python :: 3.14",
            "Programming Language :: Python :: 3.15",
            "Programming Language :: Python :: Free Threading :: 3 - Stable",
            "Programming Language :: Python :: Implementation :: CPython",
            "Programming Language :: Python :: Implementation :: PyPy",
        ],
        include_package_data=True,
        exclude_package_data={"": ["*.pyd", "*.dll", "*.so*", "*.dylib"]},
        zip_safe=False,
        cmdclass={"build_ext": build_ext_compiler_check},
        **setup_kw
    )


if __name__ == "__main__":
    main()
