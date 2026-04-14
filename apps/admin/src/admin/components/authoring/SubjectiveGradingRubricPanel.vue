<script setup>
import { computed } from 'vue'
import { joinRubricAliases, RUBRIC_PARTIAL_POLICIES, RUBRIC_STRICTNESS } from '../../utils/gradingRubric'

const props = defineProps({
  rubricModel: { type: Object, required: true }
})

const rubric = props.rubricModel

const publishedRubric = computed({
  get: () => rubric.publishedRubric,
  set: (value) => {
    rubric.publishedRubric = value
  }
})

const draftRubric = computed({
  get: () => rubric.draftRubric,
  set: (value) => {
    rubric.draftRubric = value
  }
})
</script>

<template>
  <details class="rubric-shell">
    <summary class="rubric-summary">
      <div>
        <strong>评分依据工作流</strong>
        <p>AI 只负责起草草稿，管理员审核后再将草稿发布为正式评分依据。</p>
      </div>
      <div class="summary-badges">
        <span class="summary-badge published">{{ rubric.formatStatus(rubric.publishedSummary) }}</span>
        <span class="summary-badge draft">
          {{ rubric.isEssayMode ? `${rubric.draftSummary.subQuestionCount} 个草稿评分维度` : `${rubric.draftSummary.subQuestionCount} 个草稿评分小项` }}
        </span>
      </div>
    </summary>

    <div class="rubric-body">
      <div class="workflow-grid">
        <article class="status-card published">
          <span>正式评分依据</span>
          <strong>{{ rubric.formatStatus(rubric.publishedSummary) }}</strong>
          <small>
            {{ rubric.publishedSummary.subQuestionCount }} 个{{ rubric.isEssayMode ? '评分维度' : '评分小项' }} / {{ rubric.publishedSummary.totalScore || 0 }} 分
          </small>
          <small v-if="rubric.publishedSummary.updatedAt || rubric.publishedSummary.updatedBy">
            {{ rubric.publishedSummary.updatedBy || '未知来源' }} · {{ rubric.publishedSummary.updatedAt || '未记录时间' }}
          </small>
        </article>
        <article class="status-card draft">
          <span>评分依据草稿</span>
          <strong>{{ rubric.formatStatus(rubric.draftSummary) }}</strong>
          <small>
            {{ rubric.draftSummary.subQuestionCount }} 个{{ rubric.isEssayMode ? '评分维度' : '评分小项' }} / {{ rubric.draftSummary.totalScore || 0 }} 分
          </small>
          <small v-if="rubric.draftSummary.updatedAt || rubric.draftSummary.updatedBy">
            {{ rubric.draftSummary.updatedBy || 'ai' }} · {{ rubric.draftSummary.updatedAt || '待确认时间' }}
          </small>
        </article>
      </div>

      <div class="rubric-toolbar">
        <div>
          <p class="rubric-kicker">Rubric Draft</p>
          <h4>评分依据草稿编辑</h4>
        </div>
        <div class="rubric-actions">
          <button type="button" class="ghost-btn" :disabled="rubric.generatingRubric" @click="rubric.generateGradingRubric">
            {{ rubric.generatingRubric ? 'AI 生成中...' : 'AI 生成评分依据草稿' }}
          </button>
          <button type="button" class="ghost-btn strong" :disabled="!draftRubric.subQuestions?.length" @click="rubric.publishGradingRubricDraft">
            发布草稿为正式评分依据
          </button>
          <button type="button" class="ghost-btn" @click="rubric.syncDraftTotalScore">同步草稿总分</button>
        </div>
      </div>

      <div v-if="rubric.gradingRubricReviewWarnings?.length" class="warning-box review">
        <strong>待人工复核风险提示</strong>
        <ul>
          <li v-for="item in rubric.gradingRubricReviewWarnings" :key="item">{{ item }}</li>
        </ul>
      </div>

      <div v-if="rubric.gradingRubricWarnings?.length" class="warning-box">
        <strong>草稿完整性提示</strong>
        <ul>
          <li v-for="item in rubric.gradingRubricWarnings" :key="item">{{ item }}</li>
        </ul>
      </div>

      <div v-if="rubric.draftCompletenessWarnings.length && !rubric.gradingRubricWarnings?.length" class="warning-box">
        <strong>草稿完整性提示</strong>
        <ul>
          <li v-for="item in rubric.draftCompletenessWarnings" :key="item">{{ item }}</li>
        </ul>
      </div>

      <details v-if="rubric.hasPublishedContent" class="published-preview">
        <summary>查看当前正式评分依据摘要</summary>
        <ul class="sub-list">
          <li v-for="item in publishedRubric.subQuestions" :key="`${item.label}-${item.prompt}`">
            {{ item.label }} · {{ item.maxScore }} 分 · {{ item.prompt || '待补充该维度的评分说明' }}
          </li>
        </ul>
        <p v-if="rubric.isEssayMode" class="muted small">
          styleNotes {{ publishedRubric.extension?.styleNotes?.length || 0 }} 条 ·
          outline {{ publishedRubric.extension?.outline?.expectedSections?.length || 0 }} 项
        </p>
      </details>

      <div v-if="!rubric.hasDraftContent" class="empty-box">
        当前还没有评分依据草稿。可以先点上方按钮，让 AI 先自动起草，再人工审核。
      </div>

      <div class="rubric-top-grid">
        <label>
          <span>草稿版本</span>
          <input v-model="draftRubric.version" type="text" />
        </label>
        <label>
          <span>草稿状态</span>
          <input v-model="draftRubric.status" type="text" readonly />
        </label>
        <label>
          <span>草稿总分</span>
          <input v-model.number="draftRubric.totalScore" type="number" min="0" step="1" />
        </label>
      </div>

      <template v-if="rubric.isEssayMode">
        <div class="essay-meta-grid">
          <label class="full">
            <span>写作评分提示</span>
            <textarea
              :value="rubric.joinLineValues(draftRubric.extension?.styleNotes)"
              rows="3"
              placeholder="每行一条，例如：优先判断是否跑题"
              @input="rubric.setEssayTextList(draftRubric, 'styleNotes', $event.target.value)"
            ></textarea>
          </label>
          <label class="full">
            <span>预期结构</span>
            <textarea
              :value="rubric.joinLineValues(draftRubric.extension?.outline?.expectedSections)"
              rows="3"
              placeholder="每行一条，例如：开头&#10;主体&#10;结尾"
              @input="rubric.setEssayExpectedSections(draftRubric, $event.target.value)"
            ></textarea>
          </label>
        </div>
      </template>

      <div class="rubric-list">
        <article v-for="(item, index) in draftRubric.subQuestions" :key="`${item.label}-${index}`" class="rubric-card">
          <div class="rubric-card-head">
            <div class="rubric-card-grid">
              <label>
                <span>{{ rubric.isEssayMode ? '评分维度' : '标号' }}</span>
                <input v-model="item.label" type="text" :readonly="rubric.isEssayMode" />
              </label>
              <label>
                <span>分值</span>
                <input v-model.number="item.maxScore" type="number" min="0" step="1" @input="rubric.syncDraftTotalScore" />
              </label>
              <label v-if="!rubric.isEssayMode">
                <span>类型</span>
                <select v-model="item.questionType">
                  <option value="result">结果型</option>
                  <option value="reasoning">说理型</option>
                </select>
              </label>
            </div>
            <button v-if="!rubric.isEssayMode" type="button" class="text-btn" @click="rubric.removeRubricSubQuestion(index)">删除</button>
          </div>

          <label class="full">
            <span>评分小项说明</span>
            <textarea v-model="item.prompt" rows="3" placeholder="这里描述评分逻辑，不必强行等于题目展示小问"></textarea>
          </label>

          <div v-if="!rubric.isEssayMode" class="rubric-card-grid">
            <label>
              <span>关联展示小问标签</span>
              <input :value="joinRubricAliases(item.sourceQuestionLabels)" type="text" placeholder="例如：(1), (2)"
                @input="rubric.setAliasList(item, 'sourceQuestionLabels', $event.target.value)" />
            </label>
            <label>
              <span>关联展示小问序号</span>
              <input :value="(item.sourceQuestionIndexes || []).join(', ')" type="text" placeholder="例如：1, 2"
                @input="rubric.setIndexList(item, 'sourceQuestionIndexes', $event.target.value)" />
            </label>
            <label>
              <span>依赖规则</span>
              <input :value="joinRubricAliases(item.requires)" type="text" placeholder="依赖前置评分小项 label"
                @input="rubric.setAliasList(item, 'requires', $event.target.value)" />
            </label>
          </div>

          <div class="rubric-card-grid">
            <label class="checkline">
              <span>前置未命中时直接不得分</span>
              <input v-model="item.blocking" type="checkbox" />
            </label>
            <label>
              <span>部分分策略</span>
              <select v-model="item.partialPolicy">
                <option v-for="policy in RUBRIC_PARTIAL_POLICIES" :key="policy" :value="policy">{{ policy }}</option>
              </select>
            </label>
          </div>

          <template v-if="item.questionType === 'result'">
            <div class="rubric-card-grid">
              <label class="full">
                <span>标准结果</span>
                <input v-model="item.resultAnswer" type="text" placeholder="例如：5 / Pj<Pk<Pi / 可以" />
              </label>
              <label class="full">
                <span>等价写法</span>
                <input :value="joinRubricAliases(item.resultAliases)" type="text" placeholder="多个结果用逗号分隔"
                  @input="rubric.setAliasList(item, 'resultAliases', $event.target.value)" />
              </label>
              <label class="full">
                <span>判分备注</span>
                <textarea v-model="item.resultGradingNotes" rows="2" placeholder="可补充严格匹配、单位等要求"></textarea>
              </label>
            </div>
          </template>

          <template v-else>
            <div class="point-list">
              <div v-if="!item.scoringPoints?.length" class="empty-inline">当前没有采分点。</div>
              <article v-for="(point, pointIndex) in item.scoringPoints" :key="`${item.label}-${pointIndex}`" class="point-card">
                <div class="rubric-card-grid compact">
                  <label>
                    <span>采分点</span>
                    <input v-model="point.title" type="text" />
                  </label>
                  <label>
                    <span>分值</span>
                    <input v-model.number="point.maxScore" type="number" min="0" step="0.5" />
                  </label>
                  <label>
                    <span>严格度</span>
                    <select v-model="point.strictness">
                      <option v-for="level in RUBRIC_STRICTNESS" :key="level" :value="level">{{ level }}</option>
                    </select>
                  </label>
                </div>
                <label class="full">
                  <span>命中说明</span>
                  <textarea v-model="point.description" rows="2" placeholder="说明命中这一采分点需要学生写出什么"></textarea>
                </label>
                <label class="full">
                  <span>同义表述</span>
                  <input :value="joinRubricAliases(point.acceptableAliases)" type="text" placeholder="多个表述用逗号分隔"
                    @input="rubric.setAliasList(point, 'acceptableAliases', $event.target.value)" />
                </label>
                <div class="rubric-card-grid">
                  <label>
                    <span>依赖哪些前置评分小项</span>
                    <input :value="joinRubricAliases(point.requires)" type="text" placeholder="例如：(1)-结果"
                      @input="rubric.setAliasList(point, 'requires', $event.target.value)" />
                  </label>
                  <label class="checkline">
                    <span>前置未命中时直接不得分</span>
                    <input v-model="point.blocking" type="checkbox" />
                  </label>
                  <label>
                    <span>部分分策略</span>
                    <select v-model="point.partialPolicy">
                      <option v-for="policy in RUBRIC_PARTIAL_POLICIES" :key="policy" :value="policy">{{ policy }}</option>
                    </select>
                  </label>
                </div>
                <label class="full">
                  <span>常见失分点</span>
                  <textarea v-model="point.deductionNotes" rows="2" placeholder="例如：未提到边界条件只给一半分"></textarea>
                </label>
                <button type="button" class="text-btn" @click="rubric.removeScoringPoint(item, pointIndex)">删除采分点</button>
              </article>
            </div>
            <button type="button" class="ghost-btn" @click="rubric.addScoringPoint(item)">新增采分点</button>
          </template>
        </article>
      </div>

      <div v-if="!rubric.isEssayMode" class="rubric-actions">
        <button type="button" class="ghost-btn" @click="rubric.addRubricSubQuestion('result')">新增结果型评分小项</button>
        <button type="button" class="ghost-btn" @click="rubric.addRubricSubQuestion('reasoning')">新增说理型评分小项</button>
      </div>

      <details v-if="rubric.gradingRubricDebug" class="debug-panel">
        <summary>AI 生成调试信息</summary>
        <pre>{{ rubric.formatDebug(rubric.gradingRubricDebug) }}</pre>
      </details>
    </div>
  </details>
</template>

<style scoped>
.rubric-shell {
  border: 1px solid #dbe3ee;
  border-radius: 20px;
  background: #fff
}

.rubric-summary {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  cursor: pointer;
  list-style: none
}

.rubric-summary::-webkit-details-marker {
  display: none
}

.rubric-summary strong {
  color: #0f172a;
  font-size: 15px
}

.rubric-summary p {
  margin: .28rem 0 0;
  color: #64748b;
  font-size: 13px;
  line-height: 1.6
}

.summary-badges {
  display: flex;
  gap: 8px;
  flex-wrap: wrap
}

.summary-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  padding: 6px 10px;
  font-size: 12px;
  font-weight: 800
}

.summary-badge.published {
  border: 1px solid #bbf7d0;
  background: #f0fdf4;
  color: #166534
}

.summary-badge.draft {
  border: 1px solid #bfdbfe;
  background: #eff6ff;
  color: #1d4ed8
}

.rubric-body {
  display: grid;
  gap: 14px;
  padding: 0 16px 16px
}

.workflow-grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(2, minmax(0, 1fr))
}

.status-card {
  display: grid;
  gap: 4px;
  border: 1px solid #e5edf7;
  border-radius: 18px;
  padding: 14px;
  background: #fcfdff
}

.status-card span {
  font-size: 12px;
  font-weight: 700;
  color: #64748b
}

.status-card strong {
  color: #0f172a
}

.status-card small {
  color: #64748b;
  line-height: 1.6
}

.status-card.published {
  background: #f8fffb;
  border-color: #bbf7d0
}

.status-card.draft {
  background: #f8fbff;
  border-color: #bfdbfe
}

.rubric-toolbar,
.rubric-actions,
.rubric-card-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start
}

.rubric-kicker {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: .12em;
  text-transform: uppercase;
  color: #2563eb
}

.rubric-toolbar h4 {
  margin: 0;
  color: #0f172a
}

.rubric-top-grid,
.essay-meta-grid,
.rubric-card-grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(3, minmax(0, 1fr))
}

.essay-meta-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr))
}

.rubric-card-grid.compact {
  grid-template-columns: repeat(3, minmax(0, 1fr))
}

.rubric-card,
.point-card,
.warning-box,
.empty-box,
.empty-inline,
.debug-panel,
.published-preview {
  border: 1px solid #e5edf7;
  border-radius: 18px;
  background: #fcfdff;
  padding: 14px
}

.warning-box {
  background: #fffbeb;
  border-color: #fde68a;
  color: #92400e
}

.warning-box.review {
  background: #eff6ff;
  border-color: #bfdbfe;
  color: #1d4ed8
}

.warning-box ul {
  margin: 8px 0 0;
  padding-left: 18px
}

.warning-box li+li {
  margin-top: 4px
}

.empty-box,
.empty-inline {
  color: #64748b
}

.rubric-list,
.point-list {
  display: grid;
  gap: 12px
}

.full {
  grid-column: 1/-1
}

label {
  display: grid;
  gap: 8px
}

label span {
  font-size: 12px;
  font-weight: 700;
  color: #64748b
}

.checkline {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  padding: 11px 13px;
  background: #fff
}

.checkline input {
  width: auto;
  box-shadow: none
}

input,
select,
textarea {
  width: 100%;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  color: #0f172a;
  font: inherit;
  padding: 11px 13px
}

textarea {
  resize: vertical;
  min-height: 72px
}

input:focus,
select:focus,
textarea:focus {
  outline: none;
  border-color: #60a5fa;
  box-shadow: 0 0 0 4px rgba(96, 165, 250, .15)
}

.ghost-btn,
.text-btn {
  cursor: pointer;
  border-radius: 999px;
  font-weight: 800
}

.ghost-btn {
  border: 1px solid #dbe3ee;
  background: #fff;
  color: #334155;
  padding: 10px 14px
}

.ghost-btn.strong {
  border-color: #2563eb;
  background: #eff6ff;
  color: #1d4ed8
}

.text-btn {
  border: none;
  background: transparent;
  color: #2563eb;
  padding: 0
}

.published-preview summary,
.debug-panel summary {
  cursor: pointer;
  font-weight: 700;
  color: #334155
}

.sub-list {
  margin: 10px 0 0;
  padding-left: 18px;
  color: #334155;
  line-height: 1.7
}

.muted.small {
  margin: 10px 0 0;
  color: #64748b;
  font-size: 13px
}

.debug-panel pre {
  margin: 10px 0 0;
  max-height: 280px;
  overflow: auto;
  border-radius: 14px;
  background: #0f172a;
  color: #e2e8f0;
  padding: 14px;
  white-space: pre-wrap;
  word-break: break-word
}

@media (max-width:860px) {

  .rubric-summary,
  .rubric-toolbar,
  .rubric-actions,
  .rubric-card-head {
    flex-direction: column;
    align-items: flex-start
  }

  .workflow-grid,
  .rubric-top-grid,
  .essay-meta-grid,
  .rubric-card-grid {
    grid-template-columns: 1fr
  }
}
</style>
