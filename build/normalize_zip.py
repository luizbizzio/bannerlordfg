"""Create a stable CI ZIP and compare every entry with the staged module."""
from pathlib import Path
import sys
import zipfile


def normalize(archive, module):
    expected = {p.relative_to(module.parent).as_posix(): p for p in module.rglob("*") if p.is_file()}
    temp = archive.with_suffix(".tmp")
    try:
        with zipfile.ZipFile(archive) as source, zipfile.ZipFile(temp, "w") as target:
            entries = [item for item in source.infolist() if not item.is_dir()]
            if len(entries) != len(expected) or {i.filename for i in entries} != set(expected):
                raise ValueError("Unexpected, missing or duplicate ZIP entries")
            for name in sorted(expected):
                data = source.read(name)
                if data != expected[name].read_bytes():
                    raise ValueError("ZIP differs from the module: " + name)
                item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                item.create_system = 3
                item.external_attr = 0o100644 << 16
                target.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        with zipfile.ZipFile(temp) as result:
            for name, path in expected.items():
                if result.read(name) != path.read_bytes():
                    raise ValueError("Normalized ZIP differs: " + name)
        temp.replace(archive)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    normalize(Path(sys.argv[1]), Path("Module/BannerlordFG"))
