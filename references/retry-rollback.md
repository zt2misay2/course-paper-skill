# 局部回滚与迭代

结课论文写作不是一次性生成。用户审阅意见通过局部回滚机制进入生产循环，避免全量重写，保留已确认的工作。

## 回滚触发条件

用户反馈进入 `user_feedback_log` 后，根据反馈内容确定回滚范围：

| 反馈内容 | 回滚范围 | 重运行子 Agent |
|---------|---------|--------------|
| 调整论文主题 | 全局 | 架构 Agent + 文献 Agent + 证据 Agent + 正文 Agent |
| 更换论文范式 | 全局 | 架构 Agent + 证据 Agent + 正文 Agent |
| 替换某章论点 | 该章节及其子树 | 证据 Agent（该节点） + 正文 Agent（受影响节点） |
| 补充文献 | 仅受影响节点 | 文献 Agent + 证据 Agent（该节点） + 正文 Agent（受影响节点） |
| 调整某节结构 | 该节及其子节点 | 架构 Agent（局部） + 正文 Agent（受影响节点） |
| 修改某个声称 | 该声称所在节点 | 证据 Agent（该声称） + 正文 Agent（该节点） |
| 调整风格偏好 | 全局正文 | 风格 Agent + 正文 Agent（全部改写） |
| 补充案例材料 | 仅受影响节点 | 证据 Agent（该节点） + 正文 Agent（受影响节点） |

## 回滚记录结构

```yaml
rollback_record:
  feedback_id: "F001"
  user_feedback: ""
  priority: "high | medium | low"
  affected_scope: "global | chapter | section | claim | source | style"
  affected_ids: []
  agents_to_rerun: []
  preserved_state: []
  new_constraints: []
  completion_check: ""
```

### 字段说明

- `feedback_id`：反馈在日志中的唯一标识
- `user_feedback`：用户原始反馈（保持原样）
- `priority`：由中央 Agent 判断的优先级
  - `high`：涉及选题、范式、核心论点的变更
  - `medium`：涉及文献补充、章节结构调整
  - `low`：涉及局部表述、单节点修改
- `affected_scope`：影响范围
- `affected_ids`：受影响的节点、声称、来源 ID 列表
- `agents_to_rerun`：需要重新运行的子 Agent 列表
- `preserved_state`：冻结保留的状态字段（不受回滚影响的部分）
- `new_constraints`：从本次反馈中提取的新约束（写入任务画像供本轮和后续轮次使用）
- `completion_check`：回滚完成后确认反馈已被落实的检查项

## 回滚执行流程

1. **解析反馈**：中央 Agent 读取用户反馈，确定 `affected_scope` 和 `affected_ids`
2. **冻结状态**：将不在影响范围内的任务画像字段写入 `preserved_state`
3. **清理受影响节点**：删除受影响节点的正文、证据绑定和局部审计结果
4. **提取新约束**：将用户反馈中的新约束写入任务画像
5. **调度子 Agent**：按 `agents_to_rerun` 调度相关子 Agent 重新生成
6. **写入约束**：新一轮运行时，子 Agent 需要将新约束作为高优先级输入
7. **验证完成**：审计 Agent 检查 `completion_check` 中的项目是否已落实

## 反馈多轮累积

同一节点可能经历多轮反馈。中央 Agent 需要：
1. 保持 `user_feedback_log` 完整记录所有轮次反馈
2. 处理最新反馈时，检查是否与历史反馈冲突
3. 如果新反馈与旧反馈冲突，以新反馈为准（用户已改变意见）
4. 如果新反馈与旧反馈互补（不同维度），合并约束

## 回滚边界

以下情况不回滚：
- 已通过最终审计并交付的稿件（除非用户明确要求修订）
- 用户反馈中的意见与课程要求明确冲突（由中央 Agent 标记并告知用户）
- 用户反馈中的意见缺乏可执行性（如"写得更好"），需要请用户具体化

## 与审阅包的衔接

用户审阅包中的待确认项（如 routed paradigm 是否正确、文献关系矩阵是否合理、占位符处理方案是否接受）是回滚的主要输入源。中央 Agent 在生成审阅包时，对每个待确认项给出来源依据，降低用户在审阅阶段的决策负担。

## 审计跟踪

每次回滚完成后，审计 Agent 从 `user_feedback_log` 中读取最新一组高优先级反馈，逐条检查反馈是否在正文中已被落实。未落实的反馈写入 `audit_findings`，中央 Agent 需要继续修复或告知用户当前材料无法支撑该反馈要求的修改。
