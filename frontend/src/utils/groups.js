/** 按态度或类型划分人物；people: [{ name, stance, type }] */
export const STANCES = ['opposing', 'neutral', 'observer', 'supportive']

/** 选择框的选项: { key, stance? , type?, count } */
export const groupsOf = (people) => {
  const count = (field, value) => people.filter(person => person[field] === value).length
  const types = [...new Set(people.map(person => person.type).filter(Boolean))].sort()
  return [
    ...STANCES.map(stance => ({ key: `stance:${stance}`, stance, count: count('stance', stance) })),
    ...types.map(type => ({ key: `type:${type}`, type, count: count('type', type) }))
  ].filter(group => group.count > 0)
}

export const inGroup = (person, key) => {
  if (!key) return true
  const [field, value] = [key.slice(0, key.indexOf(':')), key.slice(key.indexOf(':') + 1)]
  return person?.[field] === value
}

/** "SoloStylist" -> "Solo Stylist" */
export const typeLabel = (type) => type.replace(/([a-z])([A-Z])/g, '$1 $2')
