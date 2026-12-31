/** 发言的编号、类型和回复对象，与后端 ReportEvidence 一致 */
const KINDS = { CREATE_POST: 'post', QUOTE_POST: 'quote', CREATE_COMMENT: 'comment' }

const byTime = (a, b) => (a.timestamp < b.timestamp ? -1 : a.timestamp > b.timestamp ? 1 : 0)

/** 开场帖子同时发布在两个平台，只算一次；编号 P1… 与报告中的相同 */
export const numberStatements = (actions) => {
  const found = new Map()
  for (const action of [...actions].sort(byTime)) {
    const kind = KINDS[action.action_type]
    const args = action.action_args
    const text = kind === 'quote' ? args.quote_content : args.content
    if (!kind || !text) continue
    const key = JSON.stringify([action.agent_name, text])
    if (found.has(key)) continue
    found.set(key, {
      number: `P${found.size + 1}`,
      kind,
      text,
      author: action.agent_name,
      round: action.round_num,
      parent: { quote: args.original_author_name, comment: args.post_author_name }[kind],
      parentText: { quote: args.original_content, comment: args.post_content }[kind]
    })
  }
  const statements = [...found.values()]
  // 评论或引用的原帖；内容被截断时找不到
  for (const statement of statements) {
    if (!statement.parent) continue
    statement.parentNumber = statements.find(item =>
      item.author === statement.parent && item.text === statement.parentText)?.number
  }
  return statements
}
