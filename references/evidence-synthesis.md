# 声称矩阵与证据合成

证据 Agent 的任务是将所有可用材料绑定到论证节点上，同时建立材料之间的关系。它的输出直接决定正文 Agent 能写什么。

## 声称矩阵

每条声称必须有一个来源和一个覆盖状态：

```yaml
claim_matrix_item:
  claim_id: "C001"
  node_id: "C2.1"
  claim_text: ""
  source_ids: ["L001", "C001"]
  source_types: ["literature", "course_material"]
  evidence_path: ""
  coverage_status: "covered | weak | placeholder"
  notes: ""
```

### 字段说明

- `claim_id`：声称在矩阵中的唯一标识
- `node_id`：该声称对应的论证节点 ID（来自章节树）
- `claim_text`：该声称的完整表述
- `source_ids`：支撑该声称的所有来源 ID
- `source_types`：各来源的类型（文献、课程材料、案例材料、数据材料）
- `evidence_path`：从材料到声称的解释路径（如"L001 的第 3 节提供了该主张的经验证据"）
- `coverage_status`：覆盖状态
  - `covered`：至少两类来源支撑
  - `weak`：只有单一来源支撑
  - `placeholder`：完全无来源支撑，依赖模型常识

## 文献合成矩阵

合成矩阵是连接多篇文献的桥梁结构，它记录在同一论证节点内文献之间的关系和综合计划：

```yaml
synthesis_matrix_item:
  node_id: "C2.1"
  local_claim: ""
  source_ids: ["L001", "L003", "C002"]
  material_relation: "mutual_support | progressive | contrast | counterexample | different_dimensions | method_support"
  synthesis_sentence_plan: ""
  warrant: ""
  evidence_status: "covered | weak | placeholder"
  placeholder: ""
```

### 字段说明

- `node_id`：对应的论证节点 ID
- `local_claim`：该节点的局部论点
- `source_ids`：关联的来源 ID 列表
- `material_relation`：材料之间的关系类型（定义见 literature-recovery.md）
- `synthesis_sentence_plan`：综合表达的句式计划（如"先是A和B的共识，再介绍C的深化，最后说明D的反例约束"）
- `warrant`：推理担保——为什么这些材料可以支撑该局部论点
- `evidence_status`：该节点的综合证据状态
- `placeholder`：如果状态为 placeholder，此处给出建议的占位符内容

## 三矩阵协同

证据 Agent 同时维护三个矩阵的关系：
1. **声称矩阵**（claim → sources）：单向绑定，回答"每个声称由什么材料支撑"
2. **合成矩阵**（sources → relations → claims）：多向关系，回答"在同一论证节点内材料如何相互作用"
3. **章节树**（chapters → nodes）：结构容器，回答"每个论证节点属于哪个论文章节"

三个矩阵的 node_id 必须互相对应。如果某个节点在声称矩阵和合成矩阵中都有条目，正文 Agent 会先读取合成矩阵的关系计划，再读取声称矩阵的具体证据。

## 覆盖状态与占位符的联动

当证据 Agent 在声称矩阵中标记某条目为 `weak` 或 `placeholder` 时：
1. 在合成矩阵的同一 node_id 条目中同步写入 `evidence_status` 和 `placeholder` 建议
2. 在任务画像的 `evidence.placeholder_list` 中添加对应条目
3. 正文 Agent 在生成该节点时，通过占位符语法显式标记材料空位
4. 未处理的占位符在最终审计时阻断交付

## 证据充分性分级

- 充分：论证节点拥有两类及以上来源支撑，且来源之间至少有一组明确的关系（共识、递进、分歧或互补）
- 待补强：只有单一来源支撑，需要在审阅阶段确认是否接受有限声称或补充材料
- 不足：无材料支撑。正文 Agent 只能写入占位符，不能编造内容
