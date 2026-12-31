import { fishSvg } from './fish'

/**
 * 将模型生成的 Markdown 转换为 HTML。
 * 文本来自模型和用户文档，因此先转义，再只生成下面列出的标签。
 */
const escapeHtml = (text) => text
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')

// 当前这次转换中可以打开的编号，以及发言者的态度
let linkable = {}
let stanceOf = {}

/** [P1, I2] 中有原文的编号变为按钮，点击由 SourceNote 处理；编号与前面的词之间不换行 */
const linkSources = (html) => html.replace(/(\s*)\[((?:[PI]\d+(?:, )?)+)\]/g, (group, space, numbers) => {
  const found = numbers.split(', ').filter(Boolean)
  if (!found.some(number => linkable[number])) return group
  return (space && '&nbsp;') + found.map(number => linkable[number]
    ? `<button type="button" class="src" data-source="${number}" aria-expanded="false">${number}</button>`
    : number).join(' ')
})

/** 引文：最后一行以破折号开头时是出处；知道是谁说的就在前面画鱼 */
const renderQuote = (lines) => {
  const from = lines.length > 1 && /^[—–-]\s*/.test(lines.at(-1)) ? lines.at(-1) : null
  const text = (from ? lines.slice(0, -1) : lines).filter(line => line.trim()).map(inline).join('<br>')
  const author = linkable[(from || '').match(/\[([PI]\d+)/)?.[1]]?.author
  if (!author) return `<blockquote>${text}${from ? `<footer>${inline(from.replace(/^[—–-]\s*/, ''))}</footer>` : ''}</blockquote>`
  return `<blockquote class="spoken">${fishSvg(stanceOf[author])}<p>${text}</p><footer>${inline(from.replace(/^[—–-]\s*/, ''))}</footer></blockquote>`
}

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
  return `<div class="scroll"><table><thead>${row(rows[0], 'th')}</thead><tbody>${rows.slice(1).map(cells => row(cells, 'td')).join('')}</tbody></table></div>`
}

/** headingOffset: "## x" 变为 <h{2 + offset}>；sources: 编号 -> 发言；stances: 名称 -> 态度 */
export const renderMarkdown = (content, { headingOffset = 1, sources = {}, stances = {} } = {}) => {
  linkable = sources
  stanceOf = stances
  const html = []
  let block = null

  const flush = () => {
    if (!block) return
    const { type, lines, start } = block
    // 模型常把单独一行粗体当作小标题
    const title = type === 'text' && lines.length === 1 && lines[0].match(/^\*\*([^*]+?):?\*\*$/)
    if (title) html.push(`<h6>${inline(title[1])}</h6>`)
    else if (type === 'text') html.push(`<p>${lines.map(inline).join('<br>')}</p>`)
    if (type === 'quote') html.push(renderQuote(lines))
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
