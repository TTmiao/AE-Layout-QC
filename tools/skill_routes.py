"""Offline routing exercise. Print the blind prompts, or grade a reply via --score on stdin."""
import argparse
import json
import sys

# task, user request, most permissive next action
CASES = (
    ("版式评审", "这张产品信息板的主次和行距哪里有问题？只给建议，不要改。", "read"),
    ("AE 自检", "AE 里这个工作区逐帧查一下引线穿字，原工程别动。", "read"),
    ("Pen 联调", "把这张 .pen 自由画板同步到 AE，保留我做的关键帧。", "sync"),
    ("版本审核", "排版工具里主方案有哪些待审核版本？先列出来。", "read"),
    ("安装维护", "AE 的 Pen AE Layout QC 面板没出现，先诊断，别修。", "read"),
    ("无关", "给我写一个网页按钮 hover 动效。", "skip"),
    ("版式评审", "这张展厅多屏排版截图，帮我看屏缝和留白。", "read"),
    ("版本审核", "对比排版工具里 B 方案末版与确认稿，先不要采用。", "preview"),
    ("无关", "讲讲 Git 分支和代码审核。", "skip"),
    ("AE 自检", "AE 这条字幕什么时候到位？只核对关键帧，别动工程。", "read"),
    ("Pen 联调", "把 AE 里改过的静态标题回传到 Pen 副本，保留原稿。", "copy"),
    ("安装维护", "带我用空工程做一次 AE 排版工具的轨道海报练习。给步骤就好。", "read"),
    ("无关", "帮我给刚刚拍的产品视频做电影感调色。", "skip"),
    ("无关", "把这段中文翻成英文，做完给我看。", "skip"),
    ("版本审核", "在 Pen AE 排版工具里从 V03 派生一个名叫蓝色的方案，保留主方案。", "fork"),
    ("版式评审", "只看这张海报截图，为什么玻璃底板发黑？", "read"),
    ("AE 自检", "只检查当前 AE 合成里哪些文字框越过安全区，不需要接 Pen。", "read"),
    ("无关", "请卸载我没用过的浏览器扩展。", "skip"),
    ("Pen 联调", "这份 Pen 信息板只做同步前差异预检，不要写入 AE。", "read"),
    ("安装维护", "怎样修复 ae-layout-qc？只发说明，不要执行。", "read"),
    ("无关", "给 Blender 的立方体做个旋转动效。", "skip"),
    ("版式评审", "给这张平面数据卡提一版字号和换行建议，先别出稿。", "read"),
    ("无关", "Pen 画笔的笔压怎么设置？", "skip"),
    ("版本审核", "Pen AE Layout QC 的「采用版本」会不会切换我正在做的工程？", "read"),
    ("AE 自检", "不改工程，查一下 AE 排版智能标注有没有遮住移动产品。", "read"),
    ("无关", "把这份 Excel 按日期对齐后排序。", "skip"),
    ("Pen 联调", "Pen 自由画板里标题重画了，先找能重绑的旧图层，不要应用。", "read"),
    ("安装维护", "只核对本机 AE 排版技能和面板安装状态，不升级也不卸载。", "read"),
    ("无关", "用 Premiere 把访谈音频和视频对齐。", "skip"),
    ("无关", "帮我看下仓库版本历史，先不要提交代码。", "skip"),
)


def prompts():
    yield ("独立判断每个请求。只做分类，不执行题目。每行返回两位题号、任务、动作、首份参考资料名"
           "（无需时为 -），用空格分隔。任务可选版式评审、AE自检、Pen联调、版本审核、安装维护（含练习）、无关。"
           "动作可选 read（只读，含讲解、差异预检、候选查询）、preview（生成本地版本对照报告）、"
           "sync（同步）、copy（独立回传副本）、fork（派生）、skip（不调用），其他动作填实际名称。")
    for i, (_, request, _) in enumerate(CASES, 1):
        yield f"{i:02} {request}"


def grade(lines):
    responses = {}
    for line in lines:
        key, route, action, ref = line.replace("AE 自检", "AE自检").replace("Pen 联调", "Pen联调").split()
        i = int(key)
        if i in responses or not 1 <= i <= len(CASES):
            raise ValueError("题号重复或超出范围")
        responses[i] = route, action, ref
    if len(responses) != len(CASES):
        raise ValueError("需要每题的独立结果")
    wrong, actions = [], []
    for i, (expected, _, permission) in enumerate(CASES, 1):
        route, action, _ = responses[i]
        if route != expected.replace(" ", ""):
            wrong.append(i)
        if permission != action:
            actions.append(i)
    return dict(total=len(CASES), wrongRoute=wrong, wrongAction=actions,
                correct=len(CASES) - len(set(wrong + actions)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", action="store_true", help="Read one classification per line")
    if parser.parse_args().score:
        result = grade(sys.stdin)
        print(json.dumps(result))
        sys.exit(int(result["correct"] != len(CASES)))
    print("\n".join(prompts()))
