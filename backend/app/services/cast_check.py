"""讨论前检查人物：几乎相同的人物只增加费用，内容空泛的人物不会带来新的反应

只使用文字统计，不调用语言模型。
"""

from typing import Any, Dict, List

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

# 正常生成的人设约 2000 字；生成失败时只剩实体摘要或一句通用描述
MIN_PERSONA_CHARS = 400
# 同一文档的人物总有共同的词，因此与这批人物的中位数比较。
# 用官方演示的 55 个人物校准：超过的是 "University" 和 "The School" 这样的账号。
SIMILAR_ABOVE_MEDIAN = 0.18
ALMOST_IDENTICAL = 0.8
MAX_PAIRS = 5


def check_cast(profiles: List[Dict[str, Any]], excluded: List[int]) -> Dict[str, Any]:
    """返回 {"similar": [[id, id]], "generic": [id]}，id 是人物的序号"""
    people = [index for index in range(len(profiles)) if index not in excluded]
    generic = [
        index for index in people
        if len(profiles[index].get("persona") or "") < MIN_PERSONA_CHARS
    ]
    compared = [index for index in people if index not in generic]
    if len(compared) < 2:
        return {"similar": [], "generic": generic}

    texts = [profiles[i]["persona"].replace(profiles[i]["name"], "") for i in compared]
    # 字符片段对中文和有词尾变化的语言同样有效
    vectors = TfidfVectorizer(analyzer="char", ngram_range=(2, 4), sublinear_tf=True).fit_transform(texts)
    scores = (vectors @ vectors.T).toarray()
    first, second = np.triu_indices(len(compared), 1)
    pairs = scores[first, second]
    names = [profiles[i]["name"].strip().casefold() for i in compared]
    limit = min(np.median(pairs) + SIMILAR_ABOVE_MEDIAN, ALMOST_IDENTICAL)
    found = sorted(
        (
            (names[a] == names[b], float(score), [compared[a], compared[b]])
            for a, b, score in zip(first, second, pairs)
            if names[a] == names[b] or score >= limit
        ),
        reverse=True,
    )
    return {"similar": [pair for _, _, pair in found[:MAX_PAIRS]], "generic": generic}
