# 段落节点生成与占位符机制

正文 Agent 每次只处理一个段落节点。段落节点是架构 Agent 章节树的粒度细化，包含该段落在论证链中的位置、任务和材料来源。

## 段落节点结构

```yaml
paragraph_node:
  paragraph_id: "P3.2.1"
  chapter_id: "C3.2"
  function: "define | explain | compare | analyze_case | synthesize_literature | discuss_result | transition"
  prior_context: ""
  local_question: ""
  evidence_ids: []
  synthesis_ids: []
  expected_insight: ""
  exit_target: ""
```

### 字段说明

- `paragraph_id`：段落唯一标识，三组数字分别对应章、节和段落序号
- `chapter_id`：所属二级章节 ID
- `function`：段落的论证功能
  - `define`：界定概念或术语
  - `explain`：解释机制、流程或关系
  - `compare`：比较两个对象、方法或结论
  - `analyze_case`：分析案例材料
  - `synthesize_literature`：整合多篇文献的观点
  - `discuss_result`：讨论数据或分析结果
  - `transition`：章节或段落之间的过渡衔接
- `prior_context`：承接的上文核心判断（一句话）
- `local_question`：该段落要回答的子问题
- `evidence_ids`：该段落引用的声称 ID 列表
- `synthesis_ids`：该段落引用的合成矩阵条目 ID 列表
- `expected_insight`：该段落的预期洞察或局部判断
- `exit_target`：该段落的结论应导向的下一个节点

## 段落生成顺序

正文 Agent 的写作顺序为：

1. **承接前文**：用一句话连接上一段落的结论或判断
2. **界定对象**：如果本段引入新概念、新案例或新文献组，先定义边界
3. **引入材料**：将证据矩阵中该段落的材料按关系类型组织
4. **展开解释**：说明材料如何支撑本段的局部判断
5. **形成局部判断**：给出该段落的结论性陈述
6. **过渡到后文**：预留一个承接点，使下一段落自然接续

## 不同段落类型的专项规则

### 理论推导段落

- 先约定符号、对象和条件（如"本节讨论的'规制'指政府通过行政法规对企业行为施加约束的行为"）
- 再说明变量关系与推理步骤
- 每一步推理都应有理论文献或课程材料作为来源
- 推理链结束后给出该推导对论文主问题的含义

### 案例分析段落

- 先说明案例事实（时间、地点、主体、事件、结果）
- 再说明该事实与理论概念之间的映射（"案例中X的行为对应理论中的Y概念"）
- 以案例反哺理论：案例对该理论的验证、修正或扩展
- 禁止"案例 → 套理论 → 下结论"的机械三段论

### 文献综述段落

- 先说明该段落处理的研究问题或概念维度
- 再按关系整合文献（见 literature-recovery.md 的关系规则）
- 随后给出该组文献对论文主问题的作用（支撑了什么、提供了什么、遗留了什么）
- 同一段落如果涉及三篇及以上文献，必须有关系化整合而非罗列

## 占位符机制

占位符是正文 Agent 在材料空位处的显式标记，承担幻觉控制功能。

### 占位符语法

```text
[NEED_EVIDENCE: 此处补充关于"论点名称"的案例、数据或课程材料]
[NEED_CITATION: 此处核对"文献观点"的作者、年份、页码或来源]
[NEED_USER_DECISION: 此处请用户确认论文是否保留"论证方向"]
[WEAK_CLAIM: 当前声称只有单一材料支撑，建议降级或补强]
[NEED_METHOD_DETAIL: 此处补充调查方法、样本条件或访谈对象说明]
```

### 占位符触发条件

| 条件 | 占位符类型 |
|------|-----------|
| 论点缺乏材料支撑 | `[NEED_EVIDENCE: ...]` |
| 引用信息待核对 | `[NEED_CITATION: ...]` |
| 观点方向需要用户确认 | `[NEED_USER_DECISION: ...]` |
| 声称只有单一材料支撑 | `[WEAK_CLAIM: ...]` |
| 方法细节缺失 | `[NEED_METHOD_DETAIL: ...]` |

### 占位符生命周期

```
草稿阶段：允许占位符存在，正文 Agent 在生成时写入
    │
    ▼
审阅包阶段：抽取脚本将所有占位符汇总为材料空位清单
    │
    ├── 用户选择：
    │   ├── supply: 补充材料 → 重新运行受影响节点的生成
    │   ├── downgrade: 降级为有限声称 → 正文 Agent 修改该段落
    │   ├── remove: 删去该论点 → 中央 Agent 移除该节点及其子节点
    │   └── keep_as_draft: 保留为待完善草稿 → 标记但不阻断草稿交付
    │
    ▼
最终交付阶段：
    ├── open 占位符 → 阻断交付
    ├── downgraded 占位符 → 要求对应段落已收束声称
    └── removed 占位符 → 要求正文中对应论点已移除
```

### 占位符记录

```yaml
placeholder_record:
  placeholder_id: "P001"
  location: "第三章第二节"
  related_claim: ""
  needed_material: "case | literature | data | user_view | citation_metadata"
  suggested_action: "supply | downgrade | remove | keep_as_draft"
  status: "open | resolved | downgraded | removed"
```

## 段落节点的生成流程

1. 架构 Agent 产出章节树（一级章节 + 二级章节）
2. 中央 Agent 将每个二级章节拆分为段落节点序列
3. 证据 Agent 将材料绑定到段落节点的声称和合成条目
4. 正文 Agent 逐个处理段落节点，生成段落
5. 中央 Agent 检查句间衔接、证据绑定和文献关系，再写入草稿

## 段落衔接约束

- 禁止以"本章将讨论"、"本节首先介绍"等演示者语言开篇
- 禁止以"综上所述"、"总而言之"作为每段固定的结束语
- 段落之间的过渡应当通过逻辑承接而非固定套话实现
- 每个段落的最后一句应能为下一段落提供自然的出发点
