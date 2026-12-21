# AE 原生文字动效 · Native text motion

[English](#english) · [安装与更新](install.md) · [自由画板](studio.md)

保存工程，在当前合成选中一个可见、未锁定的 2D 点文本。把播放头放在入场第一帧。打开「窗口 → Pen AE Layout QC.jsx → 文字动效」，窄面板从「更多」进入。可以独立使用这组工具，无需选择 Pen 文件。

## 先预览再应用

1. 选预设、拆分、缓动，填写总帧数、错峰帧数和强度。看下方预检是否有足够时间到位。时长 3–600 帧，错峰 0–60 帧，强度 1–200%。总时长包含错峰，长句的延迟最多占总时长的 72%。
2. 用「预览副本」在项目里创建独立合成，播放并查看文字是否挤在一起、是否盖住主体或穿过拼缝。副本共享原素材，避免在里面改共用预合成。副本不参与画板同步。
3. 回到原合成选回原层，核对播放头和参数，点「应用动效」。不自动保存。要撤销这次操作，用一次 AE 撤销。保留两枚进度关键帧的 0 和 100 数值，可在时间线上移动它们调整时长。
4. 对照原静帧，检查开始、过渡、第二枚关键帧和停留。收到新文案，先看专名、数字、单位和换行，再看标注与最终留白。保留用户的时间设计，遇到冲突停止。

| 预设 | 适用 | 需要核实 |
| --- | --- | --- |
| 模糊渐显 | 副标题与短说明 | 明亮底片上的细字边缘 |
| 逐字上浮 | 产品名与短标题 | 下方有无邻行或安全线 |
| 字距收拢 | 短主标题 | 入场比结束帧更宽 |
| 色块揭示 | 单行标题 | 按字符序号估计揭示节奏，变宽字、多行和从右到左书写需人工检查 |
| 色块标记 | 只强调一句重点 | 临时色带会在落定前消失 |
| 数字滚动 | 带半角数字的参数 | 只有数字轮换和位移，分隔符与单位一起淡入。过程数值不可用作统计读数 |
| 字符解码 | 短代号 | 用临时数字替代，避免用在须全程准确显示的文字 |
| 字符重组 | 短标题或有重复字符类别的代号 | 汉字、数字与不同字宽组的拉丁字母分开轮换，逐字到位时可暂时重字 |

## 保护边界

- 每层使用 `AEQC | Intro` 滑块和原生文字动画器，逐字、逐词、逐行由 AE 表达式选择器计算。中文分词由宿主决定，指定断行优先选逐行。整体同时到位。字符替换和揭示逐字计算，揭示有固定曲线。
- 色块使用独立形状层，跟随文本，按结束字框计算。换字或改字号后检查形状宽度及其他层对它的遮挡。已有人工位置、缩放、旋转和透明度动画原样保留，叠加结果需要回看。
- 已有文字动画器、源文本关键帧或表达式、同名控制器、蒙版、轨道遮罩、引导层、非正常伸缩和 3D 图层会阻止应用。字符替换限单行，支持常用汉字、ASCII 字母和数字，不处理代理对、变体选择符和常见组合重音。其他复杂文字宜选整体渐显。
- 依赖固定图层索引的外部表达式可能受到新增色块图层影响。先在副本检查。预设不会重写源文本。不要将预览副本当成同步原稿。
- 同步时核对进度键、表达式选择器与色块归属。保持色块紧邻文字，揭示层在上、标记层在下。改稿加层并换序时，工具只跟随已核实的色块。静态字框按到位时刻测量。默认第 3 秒的对照图可能处于动画中段，另看最后一层到位后的画面。

## English

Save the project and select one editable 2D point-text layer. Set the playhead, open **文字动效** (Text motion) in the AE panel, then choose a style, unit, easing, frame count, stagger and strength. **预览副本** creates a separate preview composition. Return to the original, verify the settings and choose **应用动效** to apply in one undo group. The tool does not save the project.

Blur, rise, tracking, block reveal, transient marker, rolling digits, decode and shuffle use native text animators. Source Text stays static. Retime the two progress keys without changing their values. Keep a settled frame inside both the layer and composition. Test intermediate frames for wider letters, neighboring labels and subject clearance. Rolling digits are decorative, unsuitable for displaying live measurements. Substitution presets require simple single-line strings. Check fonts and complex writing systems separately.

Existing text animators, Source Text animation, masks, mattes and locked layers prevent application. Shape helpers for the block and marker follow their text. Existing expressions that use numeric layer indices may respond to inserted layers. Check a duplicate first.
