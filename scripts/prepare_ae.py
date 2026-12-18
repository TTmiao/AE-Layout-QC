"""Prepare a fresh JSX job. Never starts AE. Operate inside a verified task directory."""
import argparse
import json
from pathlib import Path
import sys


def prepare(root, mode, source, project=None, png=False, isolated=False):
    root = root.resolve(strict=True)
    source = source.resolve(strict=True)
    if not root.is_dir() or not source.is_file() or source.parent != root:
        raise ValueError("输入与输出须位于同一个已核对的运行目录")
    if mode not in ("collect", "measure"):
        raise ValueError("任务类型错误")
    collect = mode == "collect"
    if collect and (not project or isolated) or not collect and (project or png):
        raise ValueError("collect 需要 --project，可加 --png。只有 measure 支持 --isolated")
    script = root / (mode + ".jsx")
    out = root / ("manifest.json" if collect else "measured.json")
    error = root / (mode + "-error.txt")
    if any(p.exists() or p.is_symlink() for p in [script, out, error]):
        raise FileExistsError("输出已存在，请保留原件并选新目录")
    data = json.loads(source.read_text(encoding="utf-8-sig"))
    include = Path(__file__).resolve().with_name(mode + "_ae.jsxinc")
    if not include.is_file() or '"' in str(include):
        raise ValueError("找不到 JSX 支持文件")
    if collect:
        project = project.resolve(strict=True)
        if not project.is_file() or project.suffix.lower() not in (".aep", ".aepx"):
            raise ValueError("请指定已保存的 AE 工程")
        if not data.get("hosts") or not data.get("map", {}).get("background"):
            raise ValueError("缺少 hosts 或 map.background")
        data.pop("measure", None)
        data.pop("pngDir", None)
        if png:
            data["pngDir"] = root.as_posix()
        call = 'if(!app.project||!app.project.file||app.project.file.fsName!==File(%s).fsName)throw Error("Project mismatch");\n' % json.dumps(project.as_posix())
        call += "var result=collectLayoutQC(JSON.parse(%s));" % json.dumps(json.dumps(data, allow_nan=False))
    else:
        if data.get("version") != 1 or not data.get("rows"):
            raise ValueError("需要有效 v1 测量清单")
        call = """if(!app.project||app.project.file||app.project.numItems||app.project.dirty)
                throw Error("Requires a new empty project in an isolated instance");
            var input=File(%s);
            input.encoding="UTF-8";
            if(!input.open("r"))throw Error("Input unreadable");
            var data=JSON.parse(input.read());input.close();
            scratch=true;
            var result=measureLayoutQC(data);""" % json.dumps(source.as_posix())
    cleanup = ""
    if isolated:
        cleanup = """if(scratch&&app.project&&!app.project.file&&app.project.numItems===0){
            app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES);app.quit();
        }"""
    body = '''#include "%s"
(function(){
    var output=File(%s),error=File(%s),scratch=false;
    function emit(file,str){
        if(file.exists)throw Error("Output already exists");
        file.encoding="UTF-8";
        if(!file.open("w"))throw Error("Output not writable");
        file.write(str);file.close();
    }
    if(output.exists||error.exists)return;
    try{
        if(typeof JSON==="undefined")throw Error("AE JSON support unavailable");
        %s
        emit(output,JSON.stringify(result));
    }catch(e){emit(error,String(e)+" @"+e.line);}
    finally{%s}
})();''' % (include.as_posix(), json.dumps(out.as_posix()), json.dumps(error.as_posix()), call, cleanup)
    with script.open("x", encoding="utf-8-sig") as f:
        f.write(body)
    return script


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["collect", "measure"])
    p.add_argument("input", type=Path)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--project", type=Path)
    p.add_argument("--png", action="store_true")
    p.add_argument("--isolated", action="store_true", help="Only for a disposable -m -noui measurement instance. Quits that instance.")
    args = p.parse_args()
    try:
        print(prepare(args.run, args.mode, args.input, args.project, args.png, args.isolated))
        return 0
    except (TypeError, OSError, ValueError, AttributeError) as e:
        print(str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())