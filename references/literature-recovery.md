# 文献卡片与关系提取

文献 Agent 的核心产出不是摘要列表，而是关系矩阵。单篇文献在进入正文前，必须明确它与同节点其他文献的关系，以及它在论证中承担的功能。

## 文献卡片结构

```yaml
literature_card:
  source_id: "L001"
  citation: ""
  source_type: "classic | recent | course | case | data"
  research_object: ""
  key_claim: ""
  method_or_basis: ""
  usable_chapter: ""
  usable_function: "background | concept | evidence | counterpoint | method | limitation"
  citation_risk: ""
```

### 字段说明

- `source_id`：唯一标识，格式为 L + 三位数字
- `citation`：完整引用信息，格式由 `task_profile.course.citation_style` 决定
- `source_type`：文献类型
  - `classic`：领域经典文献，通常是奠基性研究
  - `recent`：近年发表的追踪性文献
  - `course`：课程指定阅读文献
  - `case`：案例相关的描述性文献或报道
  - `data`：提供数据或实证材料的文献
- `research_object`：该文献研究的对象或问题
- `key_claim`：核心主张（一句话概括）
- `method_or_basis`：采用的方法或立论基础
- `usable_chapter`：该文献可用于论文的哪一章
- `usable_function`：该文献在论证中的功能身份
  - `background`：提供研究背景
  - `concept`：提供核心概念或理论
  - `evidence`：提供支撑证据
  - `counterpoint`：提供反面观点或争议
  - `method`：提供方法参照
  - `limitation`：用于说明研究边界或局限性
- `citation_risk`：引用注意事项（如"该文献的方法部分有争议"、"该文献为预印本"）

## 关系提取规则

多篇文献进入同一论证节点时，文献 Agent 通过以下关系进行分类：

```yaml
material_relations:
  mutual_support: "多篇文献对同一问题得出相近结论"
  progressive: "后一篇文献在前一篇基础上深化了问题或方法"
  object_complement: "两篇文献研究同一问题的不同侧面"
  method_complement: "两篇文献使用不同方法研究同一问题"
  divergence: "两篇文献对同一问题得出相反或显著不同的结论"
  concept_revision: "后一篇文献修正了前一篇的核心概念或理论"
  counterexample: "一篇文献的发现构成了对另一篇论点的反例约束"
  different_dimensions: "两篇文献从不同维度讨论同一问题，无直接竞争关系"
```

## 文献进入正文的顺序原则

正文中引用文献时遵循"先关系、再文献、再解释"的顺序：

1. **先关系**：先说明当前论证节点处理的研究问题或概念维度
2. **再文献**：把多篇文献按关系类型压缩为一组关系化表达
   - 互相印证的材料 → 写成同一研究判断，如"在X问题上，A、B 和 C 的研究均指向……"
   - 递进关系 → 写成问题深化过程，如"A 首先提出……，B 在此基础上引入……，C 进一步验证了……"
   - 分歧关系 → 写成争议结构，如"在X问题上，A 认为……，而 B 基于不同样本得出相反的结论……"
   - 反例关系 → 写成边界条件，如"A 的结论适用于……，但 C 在……场景下发现了相反模式"
3. **再解释**：说明这组文献与论文主问题的关系（支持了论文的哪个论点、限定了论文的哪个判断）

## 转述与整合要求

- 禁止原文复制粘贴。每篇文献的关键观点必须经过 Agent 的二次表达。
- 禁止文献罗列（如"A 认为……。B 认为……。C 认为……。D 认为……。"）。三篇及以上文献在同一段落出现时，必须有至少一处关系化整合。
- 文章人名只在必要处保留。优先让文献服务于论证推进，而非以作者名为结构中心。
- 首次出现时写出作者全名和年份，后续引用按所选引用格式规范处理。

## 风险控制

- 文献 Agent 对来源不够清晰的文献需要给出 `citation_risk` 说明。
- 不能用不存在的文献或未经验证的引用填充卡片。检索空位以 `[NEED_LITERATURE: ...]` 标记，由用户在审阅阶段补充或确认。
- 当文献卡片数量不足支撑某个论证节点时，证据 Agent 在合成矩阵中将该节点标记为 weak 或 placeholder。
