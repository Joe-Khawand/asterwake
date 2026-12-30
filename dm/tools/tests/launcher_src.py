"""The launcher's sources as the tests read and compile them: APP is android/app/src with every Java class in the one package dev.nxnative.android.

The app sorts its classes into packages by module (tools/modules.toml), so a class has to be public for another module. The tests compile a few classes at a
time against small stand-ins of the others, and cut single methods out of the sources; neither should change when a class moves to another module. So APP is
a copy in which main/java, ondevice/java and jvmtest/java each hold all their classes in one folder, without the module in the package line, without imports of
the app's own classes and without the `public` that only other modules need (it stays on what overrides something). The manifests and the C files name the
classes the same way. Everything else in APP is a link.
"""
import atexit
import re
import shutil
import tempfile
from pathlib import Path

SOURCES = Path(__file__).resolve().parents[3] / 'android/app/src'
PACKAGE = 'dev/nxnative/android'


def flat(text, module=True):
    text = re.sub(r'(?m)^import dev\.nxnative\.android\.(?:[a-z]\w*\.)?[A-Z]\w*;\n', '', text)
    text = re.sub(r'\bdev\.nxnative\.android\.[a-z]\w*(?=[.;])', 'dev.nxnative.android', text)
    out, held = [], False   # held: the line before ends with @Override
    for line in text.split('\n'):
        if module and not held and '@Override' not in line and ' main(' not in line:
            line = re.sub(r'^(\s*)public (?=[\w<])', r'\1', line)
        held = line.strip().endswith('@Override')
        out.append(line)
    return '\n'.join(out)


def _native(cpp, folder):
    """The app's own C files, with the class names of APP"""
    folder.mkdir()
    for source in cpp.iterdir():
        if source.suffix != '.c':
            (folder / source.name).symlink_to(source)
            continue
        text = re.sub(r'Java_dev_nxnative_android_[a-z]+_(?=[A-Z])', 'Java_dev_nxnative_android_', source.read_text(encoding='utf-8'))
        (folder / source.name).write_text(re.sub(r'"dev/nxnative/android/[a-z]+/', '"dev/nxnative/android/', text), encoding='utf-8')


def _build():
    top = Path(tempfile.mkdtemp(prefix='launcher_src_'))
    atexit.register(shutil.rmtree, top, ignore_errors=True)
    for entry in SOURCES.iterdir():
        java = entry / 'java'
        if not java.is_dir():
            (top / entry.name).symlink_to(entry)
            continue
        folder = top / entry.name / 'java' / PACKAGE
        folder.mkdir(parents=True)
        for other in entry.iterdir():
            if other.name == 'AndroidManifest.xml':
                (top / entry.name / other.name).write_text(re.sub(r'(android:name="\.)[a-z]\w*\.', r'\1', other.read_text(encoding='utf-8')), encoding='utf-8')
            elif other.name == 'cpp':
                _native(other, top / entry.name / 'cpp')
            elif other != java:
                (top / entry.name / other.name).symlink_to(other)
        for source in java.rglob('*.java'):
            (folder / source.name).write_text(flat(source.read_text(encoding='utf-8'), entry.name != 'jvmtest'), encoding='utf-8')
    return top.resolve()


APP = _build()


def path(name):
    """A file of the repository by its path in it, a Java class of the launcher as it is in APP"""
    app = 'android/app/src/'
    return APP / name[len(app):] if name.startswith(app) and name.endswith(('.java', '.c', 'AndroidManifest.xml')) else SOURCES.parents[2] / name
