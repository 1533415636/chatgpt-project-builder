"""Pack the four explicitly selected UTF-8 project documents. No remote actions."""
import argparse
import hashlib
from pathlib import Path
import sys
import zipfile
import io


def collect(inputs):
    entries = {}
    normalized = set()
    for index, path in enumerate(inputs):
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"请选择实际文件，不能使用目录或符号链接。{path.name}")
        if path.suffix.lower() not in {".txt", ".md"}:
            raise ValueError(f"只支持 UTF-8 的 .txt 或 .md 文件。{path.name}")
        if not path.name.startswith(f"{index:02d}"):
            raise ValueError(f"第 {index + 1} 个文件名应以 {index:02d} 开头。{path.name}")
        if any(ch in path.name for ch in ('\\', '/', ':', '\r', '\n')):
            raise ValueError("请使用常规文件名。")
        raw = path.read_bytes()
        text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        if not text.strip() or "\x00" in text or "\ufffd" in text:
            raise ValueError(f"正文为空、编码损坏或含异常字符。{path.name}")
        if text.strip() in normalized:
            raise ValueError(f"正文与其他材料完全重复，请核对。{path.name}")
        normalized.add(text.strip())
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        entries[path.name] = (raw, len(text), digest)
    return entries


def pack(inputs, target):
    if len(inputs) != 4:
        raise ValueError("需要按顺序选择 00、01、02、03 四份文件。")
    if target.suffix.lower() != ".zip":
        raise ValueError("输出文件应为 .zip。")
    if target.exists() or target.is_symlink():
        raise ValueError("输出已存在，请换一个版本名。")
    entries = collect(inputs)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, (raw, _, _) in entries.items():
            archive.writestr(name, raw)
    with zipfile.ZipFile(buf) as archive:
        if archive.namelist() != list(entries) or archive.testzip() is not None:
            raise ValueError("压缩包目录或校验失败。")
        for name, (raw, _, _) in entries.items():
            if archive.read(name) != raw:
                raise ValueError(f"文件内容不符。{name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(buf.getvalue())
    if target.read_bytes() != buf.getvalue():
        raise ValueError("保存后校验失败，请检查存储空间。")
    return entries


def main():
    parser = argparse.ArgumentParser(description="校验并打包指定的项目材料，不上传、不覆盖。")
    parser.add_argument("--out", type=Path, required=True, help="新建的 ZIP 文件")
    parser.add_argument("files", type=Path, nargs=4, help="按 00 到 03 顺序列出四个文本文件")
    args = parser.parse_args()
    try:
        entries = pack(args.files, args.out)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"未能完成打包。{exc}", file=sys.stderr)
        return 1
    for name, (_, size, digest) in entries.items():
        print(f"{name}\t{size}\tSHA256 {digest}")
    print(f"已核对四份文件。{args.out.name}。校验值按去除 UTF-8 签名、统一为 LF 的正文计算。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
