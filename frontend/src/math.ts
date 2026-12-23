// LaTeX 定界符归一化。
// 模型（尤其 GPT 系）经常输出 \(...\) 和 \[...\]，而 remark-math 只识别 $...$ 与 $$...$$，
// 不转换的话公式会按源码（如 \text{速度}=(10+2)\div2=6）直接显示出来。
// 这里把这两种定界符统一改写成 remark-math 能解析的美元符号形式：
//   - 行内：\(...\) → $...$
//   - 独立成行或多行的 \[...\] → $$ 块级公式；夹在句子中间的 \[...\] → $...$ 行内公式
// 代码块 / 行内 code 内的内容原样保留。

const CODE_SPLIT_RE = /(```[\s\S]*?```|`[^`\n]*`)/g;
// 双反斜杠的转义形式：\\( \\) 以及 \\[ \\]
const DOUBLE_DELIM_RE = /\\\\\(([\s\S]*?)\\\\\)|\\\\\[([\s\S]*?)\\\\\]/g;
// 单反斜杠形式：\( \) 以及 \[ \]
const SINGLE_DELIM_RE = /\\\(([\s\S]*?)\\\)|\\\[([\s\S]*?)\\\]/g;

/** 去掉一行里的公式定界符（用来判断这一行除公式外是否还有别的文字） */
function stripDelimiters(line: string): string {
  return line.replace(DOUBLE_DELIM_RE, "").replace(SINGLE_DELIM_RE, "");
}

function convertWith(text: string, re: RegExp): string {
  // 用独立的正则实例遍历，避免 stripDelimiters 里的 replace 重置共享正则的 lastIndex 导致死循环
  const pattern = new RegExp(re.source, "g");
  let out = "";
  let last = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(text)) !== null) {
    const start = match.index;
    const end = start + match[0].length;
    const isBracket = match[2] !== undefined;
    const body = (isBracket ? match[2] : match[1]).trim();
    out += text.slice(last, start);
    last = end;
    if (!body) continue;

    const rest = text.slice(end);
    const beforeLine = text.slice(text.lastIndexOf("\n", start - 1) + 1, start);
    const afterLine = rest.split("\n")[0] ?? "";
    const standalone =
      stripDelimiters(beforeLine).trim() === "" && stripDelimiters(afterLine).trim() === "";
    const multiline = body.includes("\n");

    // \[...\] 独立成行、或内容跨行 → 块级公式；句子中间的 \[...\] 和所有 \(...\) → 行内公式
    const isBlock = isBracket && (multiline || standalone);

    if (isBlock) {
      const indent = (/^[ \t]*/.exec(beforeLine) ?? [""])[0];
      const lines = body.split("\n").map((line) => line.trim());
      let rep = "$$\n" + indent + lines.join("\n" + indent) + "\n" + indent + "$$";
      if (rest !== "" && !rest.startsWith("\n")) rep += "\n";
      // 块级公式要另起一行；如果当前行只剩缩进空白（例如列表项内部），沿用该缩进即可
      if (out !== "" && !out.endsWith("\n")) {
        const currentLine = out.slice(out.lastIndexOf("\n") + 1);
        if (currentLine.trim() !== "") out = out.replace(/[ \t]+$/, "") + "\n";
      }
      out += rep;
    } else {
      let rep = "$" + body.replace(/\s*\n\s*/g, " ") + "$";
      // 避免相邻公式粘在一起（$A$$B$ 会被解析成一个公式），或紧跟已有的 $...$
      if (out.endsWith("$")) out += " ";
      if (rest.startsWith("$") || /^\\{1,2}[(\[]/.test(rest)) rep += " ";
      out += rep;
    }
  }

  return out + text.slice(last);
}

function convertSegment(text: string): string {
  // 先处理双反斜杠形式，再处理单反斜杠形式
  return convertWith(convertWith(text, DOUBLE_DELIM_RE), SINGLE_DELIM_RE);
}

export function normalizeMath(source: string): string {
  if (!source) return source;
  return source
    .split(CODE_SPLIT_RE)
    .map((part, index) => (index % 2 === 1 ? part : convertSegment(part)))
    .join("");
}

// --------------------------------------------------------------------------- //
// 把一段文字切成「普通文字 / 行内公式 / 块级公式」片段。
// 列表卡片里没有 Markdown 容器（line-clamp 里不能放 <p>、<div>），
// 所以用这个纯函数 + katex.renderToString 直接渲染公式，避免把 $400$ 原样显示出来。
// --------------------------------------------------------------------------- //

export interface MathSegment {
  kind: "text" | "inline" | "block";
  value: string;
}

/** 找闭合定界符；找不到返回 -1。反斜杠转义（如 \$）会被跳过 */
function findClosing(text: string, from: number, delim: string, allowNewline: boolean): number {
  for (let i = from; i < text.length; i++) {
    const ch = text[i];
    if (ch === "\\") {
      i += 1; // 跳过被转义的字符
      continue;
    }
    if (!allowNewline && ch === "\n") return -1;
    if (text.startsWith(delim, i)) return i;
  }
  return -1;
}

export function splitMath(source: string): MathSegment[] {
  // 先把 \(...\) / \[...\] 归一化成 $...$ / $$...$$，再逐字符扫描（不用 lookbehind，兼容旧 Safari）
  const text = normalizeMath(source || "");
  const segments: MathSegment[] = [];
  let buffer = "";
  const flush = () => {
    if (buffer) {
      segments.push({ kind: "text", value: buffer });
      buffer = "";
    }
  };

  let i = 0;
  while (i < text.length) {
    const ch = text[i];
    if (ch === "\\" && text[i + 1] === "$") {
      buffer += "$"; // \$ → 字面美元符号
      i += 2;
      continue;
    }
    if (ch === "$") {
      const isBlock = text[i + 1] === "$";
      const delim = isBlock ? "$$" : "$";
      const start = i + delim.length;
      // 行内公式不跨行（和 remark-math 行为一致），块级公式可以跨行
      const end = findClosing(text, start, delim, isBlock);
      if (end > start) {
        const body = text.slice(start, end).trim();
        if (body) {
          flush();
          segments.push({ kind: isBlock ? "block" : "inline", value: body });
          i = end + delim.length;
          continue;
        }
      }
      // 没有闭合（或空公式）：$ 当普通字符输出，避免吃掉后面整段文字
      buffer += ch;
      i += 1;
      continue;
    }
    buffer += ch;
    i += 1;
  }
  flush();
  return segments;
}
