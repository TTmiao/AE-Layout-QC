# 收藏与工具索引

这些是制定判断方法时读过的代表资料。用来找依据、给取舍和定位疑难。Skill 日常离线可用，无需再打开个人账户、上传工程、复制远端提示词或安装第三方仓库。外部案例的色值、构图比例和宣传说法均不作为验收标准。

## GitHub 上的设计工具与方法

| 阅读入口 | 转到实际工作中的做法 |
|---|---|
| [350 种排版 · 字体网格与东亚文字](https://github.com/nevertoday/350-layout-compositions/blob/main/docs/350/04-type-grid-cjk.md) | 先判断中轴、分栏、基线或模块网格，再看视觉重心。对比两个最契合的结构即可。 |
| [Phil Design Skills 中文排版](https://github.com/FANzR-arch/Phil-design-skills/blob/main/CHINESE-TYPOGRAPHY.md) | 汉字、英文和数字分别说明字体及字形要求，混排样张先看字面大小。 |
| [Pretext](https://github.com/chenglou/pretext) | 把文本测量从容器布局中分离，换宽度后重新验证断行。AE 里的点文本才是交付测量依据。 |
| [中文技术写作的术语和排版](https://github.com/Fenng/Tech-Doc-Style-Chinese/blob/main/references/terminology-and-typography.md) | 区分普通文案、型号、缩写和单位。保留已批准的技术名词与特殊空格。 |
| [DESIGN.md](https://github.com/google-labs-code/design.md) | 把字体角色、颜色、对齐目标和例外写成可量化的约定，另记设计原因。 |
| [Moodboard Alignment](https://github.com/zhlmi/moodboard-alignment) 与 [Impeccable](https://github.com/pbakaus/impeccable) | 把印象词转成一组可观察的决策。评审时先找最影响阅读的问题，控制一次改动的变量。 |
| [Mono-color](https://github.com/yanliudesign/mono-color-skill) | 用有限颜色、留白和共同网格让系列有连续性。板间一致时仍可变化画面裁切。 |
| [运动设计技能](https://github.com/LottieFiles/motion-design-skill) | 先确定观众注意力走向，再选时长、先后与缓动，最后复看整体节奏。 |

## X 上的公开设计案例

| 原帖或文章 | 采纳的判断 |
|---|---|
| [三秋十李 · Fontjoy](https://x.com/LgyLight/status/2112416178081874147) | 锁定已认可的字体，用自己的文案比较其余角色。 |
| [Fini.Yang · 配色与对比](https://x.com/FiniYang/status/2133544015203332603) | 同色相也能用明暗分出层次。测文字正下方的颜色，尤其是半透明板。 |
| [不叫韦恩 · 产品主视觉](https://x.com/VaneAILab/status/2129866231725617251) | 给标题和参数预留明确位置，控制光线、材质和装饰对主角的竞争。 |
| [Larus Canus · 高密度三栏](https://x.com/MrLarus/status/2097663642258768023) 与 [偏轴构图](https://x.com/MrLarus/status/2099061104785715486) | 画面和文字分工，视觉重量可以不等分。跨栏连接要避让真实硬件拼缝。 |
| [小互 · 排版图鉴](https://x.com/xiaohu/status/2095042658846806181) 与 [Dreameryanyan · 单色编辑设计](https://x.com/yanliudreamer/status/2093968800316293400) | 以同一任务比较参考，抽取结构和限制条件，用真实长标题压力测试。 |
| [Jason Zhu · 镜头接缝](https://x.com/GoSailGlobal/status/2104118927651692874) | 换场中可保留稳定位置或延续运动方向。用户指定整体交叉淡化时优先执行其节奏。 |

## 网页排版与规范

- [Cuvii · 字体排版](https://cuvii.dev/notes/zh/typography/) 取用间距分组、版面灰度、整段断行、字面高度与标点重心。见[文字细排](design.md#文字细排)。浏览器加载策略仅供理解字体替换带来的重排。

- [Fontjoy](https://fontjoy.com/) 用于锁定和比较字族，[Utopia 字阶计算器](https://utopia.fyi/type/calculator/) 用于思考不同输出尺度的层级。两者都不能替代中文覆盖检查。
- [Chrome 短标题平衡](https://developer.chrome.com/docs/css-ui/css-text-wrap-balance)、[React Wrap Balancer](https://github.com/shuding/react-wrap-balancer) 和 [MDN text-wrap](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/text-wrap) 提供断行候选的思路。优先保证语义和可用宽度。
- [W3C 中文排版需求](https://www.w3.org/TR/clreq/) 和 [Han.css](https://github.com/hanzipro/han.css) 用来核对中文行首行尾标点、汉字与西文混排等问题。遇到地区差异遵循项目要求。
- [W3C 文字对比度](https://www.w3.org/TR/WCAG22/#contrast-minimum) 作为可读性风险的参考。视频、投影与屏幕亮度环境需另验。
- [Adobe 文字层说明](https://helpx.adobe.com/after-effects/using/creating-editing-text-layers.html) 和 [AE 脚本 TextDocument 参考](https://ae-scripting.docsforadobe.dev/text/textdocument/) 用于区分点文本、段落框和真实字形。脚本属性以实机版本为准。
