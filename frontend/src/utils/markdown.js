/**
 * 将模型生成的 Markdown 转换为 HTML。
 * 文本来自模型和用户文档，因此先转义，再只生成下面列出的标签。
 */
const escapeHtml = (text) => text
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')

// 当前这次转换中可以打开的编号
let linkable = {}

/** [P1, I2] 中有原文的编号变为按钮，点击由 SourceDialog 处理 */
const linkSources = (html) => html.replace(/\[((?:[PI]\d+(?:, )?)+)\]/g, (group, numbers) =>
  `[${numbers.replace(/[PI]\d+/g, number => linkable[number]
    ? `<button type="button" class="wf-link" data-source="${number}">${number}</button>`
    : number)}]`)

const inline = (text) => linkSources(escapeHtml(text)
  .replace(/`([^`]+)`/g, '<code>$1</code>')
  .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
  .replace(/\*([^*\s][^*]*)\*/g, '<em>$1</em>'))

const LINE_TYPES = [
  ['heading', /^(#{1,6})\s+(.*)$/],
  ['rule', /^(?:-{3,}|\*{3,})$/],
  ['quote', /^>\s?(.*)$/],
  ['table', /^\s*\|(.*)\|\s*$/],
  ['ul', /^\s*[-*]\s+(.*)$/],
  ['ol', /^\s*(\d+)[.)]\s+(.*)$/]
]

const classify = (line) => {
  for (const [type, pattern] of LINE_TYPES) {
    const match = line.match(pattern)
    if (match) return { type, match }
  }
  return { type: line.trim() ? 'text' : 'blank' }
}

/** 第一行是表头，第二行是分隔线；单元格中的竖线写作 \\| */
const renderTable = (lines) => {
  const rows = lines
    .filter((line, index) => index !== 1 || !/^[\s|:-]+$/.test(line))
    .map(line => line.split(/(?<!\\)\|/).map(cell => inline(cell.trim().replace(/\\\|/g, '|'))))
  const row = (cells, tag) => `<tr>${cells.map(cell => `<${tag}>${cell}</${tag}>`).join('')}</tr>`
  return `<table><thead>${row(rows[0], 'th')}</thead><tbody>${rows.slice(1).map(cells => row(cells, 'td')).join('')}</tbody></table>`
}

/** headingOffset: "## x" 变为 <h{2 + offset}>；sources: 编号 -> 发言 */
export const renderMarkdown = (content, { headingOffset = 1, sources = {} } = {}) => {
  linkable = sources
  const html = []
  let block = null

  const flush = () => {
    if (!block) return
    const { type, lines, start } = block
    if (type === 'text') html.push(`<p>${lines.map(inline).join('<br>')}</p>`)
    if (type === 'quote') html.push(`<blockquote>${lines.map(inline).join('<br>')}</blockquote>`)
    if (type === 'table') html.push(renderTable(lines))
    if (type === 'ul') html.push(`<ul>${lines.map(line => `<li>${inline(line)}</li>`).join('')}</ul>`)
    if (type === 'ol') html.push(`<ol start="${start}">${lines.map(line => `<li>${inline(line)}</li>`).join('')}</ol>`)
    block = null
  }

  const add = (type, line, start) => {
    if (block?.type !== type) {
      flush()
      block = { type, lines: [], start }
    }
    block.lines.push(line)
  }

  for (const line of (content || '').split('\n')) {
    const { type, match } = classify(line)
    if (type === 'blank') flush()
    else if (type === 'rule') { flush(); html.push('<hr>') }
    else if (type === 'heading') {
      flush()
      const level = Math.min(match[1].length + headingOffset, 6)
      html.push(`<h${level}>${inline(match[2])}</h${level}>`)
    }
    else if (type === 'ol') add('ol', match[2], Number(match[1]))
    else if (type === 'text') add('text', line)
    else add(type, match[1])
  }
  flush()
  return html.join('')
}
