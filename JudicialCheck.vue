<template>
  <div class="app-shell">
    <!-- Header -->
    <div class="header">
      <div>
        <div class="header-title-row">
          <h1>🔍 {{ schema.title }}</h1>
          <el-tag :type="statusType">{{ schema.status }}</el-tag>
          <el-tag type="warning">{{ schema.task.riskLevel }}</el-tag>
        </div>
        <div class="sub-title">{{ schema.task.id }} · {{ schema.task.customerName }}</div>
      </div>
      <div class="header-actions">
        <button class="btn" @click="resetSession">重置</button>
        <button class="btn" @click="showDebug = !showDebug">调试</button>
        <button class="btn btn-primary" @click="exportReport">导出</button>
      </div>
    </div>

    <!-- Progress Bar -->
    <div class="progress-bar">
      <div class="progress-fill" :style="{ width: schema.progress + '%' }"></div>
    </div>

    <!-- Main Layout -->
    <div class="layout">
      <!-- Left Panel: Timeline -->
      <aside class="left-panel">
        <div class="panel-title">📋 核查进度</div>
        <div class="dynamic-timeline">
          <div
            v-for="(item, idx) in dynamicTimeline"
            :key="idx"
            class="timeline-item"
            :class="item.status"
          >
            <div class="timeline-title">{{ item.title }}</div>
            <div class="timeline-desc">{{ item.desc }}</div>
            <div v-if="item.timestamp" class="timeline-time">{{ item.timestamp }}</div>
          </div>
        </div>
      </aside>

      <!-- Main Panel -->
      <main class="main-panel">
        <!-- Alert Info -->
        <div class="card" v-if="schema.alertInfo && schema.alertInfo.length > 0">
          <div class="card-header"><span>🚨 预警情况详情</span></div>
          <div class="card-body">
            <div class="alert-merged">
              <div class="alert-main-title">司法冻结预警</div>
              <div class="alert-main-content">客户主要结算账户被司法冻结，冻结金额800万元，占授信余额40%</div>
              <div class="alert-details-grid">
                <div class="alert-detail-box">
                  <span class="alert-detail-label">冻结法院</span>
                  <span class="alert-detail-value">某市中级人民法院</span>
                </div>
                <div class="alert-detail-box">
                  <span class="alert-detail-label">案由</span>
                  <span class="alert-detail-value">合同纠纷</span>
                </div>
                <div class="alert-detail-box">
                  <span class="alert-detail-label">冻结金额</span>
                  <span class="alert-detail-value">¥8,000,000</span>
                </div>
                <div class="alert-detail-box">
                  <span class="alert-detail-label">冻结比例</span>
                  <span class="alert-detail-value">40%</span>
                </div>
                <div class="alert-detail-box">
                  <span class="alert-detail-label">账户性质</span>
                  <span class="alert-detail-value">基本结算账户</span>
                </div>
                <div class="alert-detail-box">
                  <span class="alert-detail-label">预警等级</span>
                  <span class="alert-detail-value highlight">中高风险</span>
                </div>
                <div class="alert-detail-box">
                  <span class="alert-detail-label">触发规则</span>
                  <span class="alert-detail-value">冻结比例≥30%</span>
                </div>
                <div class="alert-detail-box">
                  <span class="alert-detail-label">建议措施</span>
                  <span class="alert-detail-value">立即启动专项核查</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Main Content Card -->
        <div class="card" v-if="schema.main.type !== 'initial'">
          <div class="card-header">
            <div>
              <div class="runtime-title">{{ schema.main.title }}</div>
              <div class="runtime-desc">{{ schema.main.description }}</div>
            </div>
          </div>
          <div class="card-body">
            <!-- Direction Selection (form) -->
            <template v-if="schema.main.type === 'form'">
              <div class="selection-summary">
                <span>共 <span class="count">{{ directions.length }}</span> 个方向</span>
                <span>已选择 <span class="count">{{ selectedDirections.length }}</span> 个</span>
              </div>
              <div class="direction-grid">
                <div
                  v-for="dir in directions"
                  :key="dir.id"
                  class="direction-card"
                  :class="{ selected: selectedDirections.includes(dir.id), 'new-item': isNewDirection(dir.id) }"
                  @click="toggleDirection(dir.id)"
                >
                  <div class="direction-card-header">
                    <span class="direction-card-title">{{ dir.title }}</span>
                    <div class="direction-card-info" @click.stop="showDirectionDetail(dir)" title="查看详情">?</div>
                  </div>
                  <div class="direction-card-badges">
                    <span class="direction-card-badge" :class="dir.priority">{{ dir.priority.toUpperCase() }}</span>
                    <span class="direction-card-badge" :class="dir.source === 'llm_generated' ? 'llm' : 'rule'">{{ dir.source === 'llm_generated' ? '🤖 LLM' : '📋 规则' }}</span>
                  </div>
                </div>
              </div>
              <div class="custom-area">
                <div style="font-weight:600;margin-bottom:8px;">➕ 添加自定义方向</div>
                <textarea v-model="customDirection" placeholder="输入自定义核查方向描述..."></textarea>
                <button class="btn" style="margin-top:8px;" @click="addCustomDirection" :disabled="loading">添加</button>
              </div>
            </template>

            <!-- Action Plan -->
            <template v-else-if="schema.main.type === 'action_plan'">
              <div class="action-plan-container">
                <div class="action-plan-section">
                  <div class="section-title">📋 系统建议行动计划</div>
                  <div class="action-list">
                    <div v-for="(action, idx) in schema.main.actionPlan" :key="idx" class="action-item">
                      <span class="action-number">{{ idx + 1 }}</span>
                      <span class="action-text">{{ action }}</span>
                    </div>
                  </div>
                </div>
                <div class="action-plan-section" v-if="schema.main.customActions && schema.main.customActions.length > 0">
                  <div class="section-title">✏️ 自定义行动计划</div>
                  <div class="action-list">
                    <div v-for="(action, idx) in schema.main.customActions" :key="'custom-' + idx" class="action-item custom">
                      <span class="action-number">{{ idx + 1 }}</span>
                      <span class="action-text">{{ action }}</span>
                    </div>
                  </div>
                </div>
              </div>
            </template>

            <!-- Final Result -->
            <template v-else-if="schema.main.type === 'final_result'">
              <div class="final-result-container">
                <div class="result-summary">
                  <div class="success-icon">✅</div>
                  <div class="success-title">核查已完成并提交</div>
                  <div class="success-desc">所有核查结果和行动计划已保存</div>
                </div>
                <div class="result-detail">
                  <div class="detail-section" v-if="schema.main.cards && schema.main.cards.length > 0">
                    <div class="section-title">📊 核查结果</div>
                    <div class="result-cards">
                      <div v-for="card in schema.main.cards" :key="card.title" class="result-card">
                        <div class="result-card-title">
                          {{ card.title }}
                          <el-tag :type="card.level === 'high' ? 'danger' : 'warning'" size="small">{{ card.level === 'high' ? '高风险' : '中风险' }}</el-tag>
                        </div>
                        <p>{{ card.content }}</p>
                      </div>
                    </div>
                  </div>
                  <div class="detail-section" v-if="schema.main.actionPlan && schema.main.actionPlan.length > 0">
                    <div class="section-title">📋 行动计划</div>
                    <div class="action-list">
                      <div v-for="(action, idx) in schema.main.actionPlan" :key="idx" class="action-item">
                        <span class="action-number">{{ idx + 1 }}</span>
                        <span class="action-text">{{ action }}</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </template>

            <!-- Analysis Result -->
            <template v-else-if="schema.main.type === 'analysis_result'">
              <div class="result-cards">
                <div v-for="card in schema.main.cards" :key="card.title" class="result-card">
                  <div class="result-card-title">
                    {{ card.title }}
                    <el-tag :type="card.level === 'high' ? 'danger' : card.level === 'medium' ? 'warning' : 'success'" size="small">
                      {{ card.level === 'high' ? '高风险' : card.level === 'medium' ? '中风险' : '低风险' }}
                    </el-tag>
                  </div>
                  <p>{{ card.content }}</p>
                </div>
              </div>
              <table v-if="schema.main.table" class="result-table">
                <thead><tr><th v-for="col in schema.main.table.columns" :key="col">{{ col }}</th></tr></thead>
                <tbody><tr v-for="(row, i) in schema.main.table.rows" :key="i"><td v-for="(cell, j) in row" :key="j">{{ cell }}</td></tr></tbody>
              </table>
            </template>

            <!-- Initial State -->
            <template v-else>
              <div class="initial-state">
                <div class="initial-icon">📋</div>
                <div class="initial-title">司法冻结预警核查</div>
                <div class="initial-desc">点击下方"启动核查"按钮开始风险核查流程</div>
              </div>
            </template>
          </div>
        </div>

        <!-- Initial State Card (when type is 'initial') -->
        <div class="card" v-else>
          <div class="card-body">
            <div class="initial-state">
              <div class="initial-icon">📋</div>
              <div class="initial-title">司法冻结预警核查</div>
              <div class="initial-desc">点击下方"启动核查"按钮开始风险核查流程</div>
            </div>
          </div>
        </div>

        <!-- Debug Panel -->
        <div v-if="showDebug" class="debug-panel">{{ debugInfo }}</div>
      </main>

      <!-- Right Panel -->
      <aside class="right-panel">
        <div class="panel-title">💡 AI 建议</div>
        <div v-if="schema.assistant.suggestions.length">
          <div v-for="(item, idx) in schema.assistant.suggestions" :key="idx" class="suggestion-item">{{ item }}</div>
        </div>
        <div v-else class="empty-state" style="padding:20px;">暂无建议</div>

        <div class="panel-title" style="margin-top:20px;">⚠️ 风险提示</div>
        <div v-if="schema.assistant.risks.length">
          <div v-for="risk in schema.assistant.risks" :key="risk.text" class="risk-alert" :class="risk.level">{{ risk.text }}</div>
        </div>
        <div v-else class="empty-state" style="padding:20px;">暂无风险提示</div>

        <div class="panel-title" style="margin-top:20px;">🔧 可用工具</div>
        <div v-for="t in schema.assistant.tools" :key="t.name" class="tool-row">
          <span>{{ t.name }}</span>
          <el-tag :type="t.status === '可调用' ? 'success' : 'primary'" size="small">{{ t.status }}</el-tag>
        </div>
      </aside>
    </div>

    <!-- Footer -->
    <div class="footer">
      <button class="btn" @click="goBack" :disabled="schema.step <= 1">← 返回</button>
      <div>
        <button
          v-for="action in schema.main.actions"
          :key="action.id"
          class="btn"
          :class="action.type === 'primary' ? 'btn-primary' : ''"
          :disabled="loading"
          @click="handleAction(action.id)"
        >
          <span v-if="loading">⏳ </span>{{ action.label }}<span v-if="action.type === 'primary'"> →</span>
        </button>
      </div>
    </div>
  </div>
</template>

<script>
import { ElMessageBox, ElTag } from 'element-plus';

const API_BASE = 'http://localhost:8000';

// 默认预警信息
const DEFAULT_ALERT_INFO = [
  {
    title: '司法冻结预警',
    content: '客户主要结算账户被司法冻结，冻结金额800万元，占授信余额40%',
    details: [
      { label: '冻结法院', value: '某市中级人民法院' },
      { label: '案由', value: '合同纠纷' },
      { label: '冻结金额', value: '¥8,000,000' },
      { label: '冻结比例', value: '40%' },
      { label: '账户性质', value: '基本结算账户' }
    ]
  },
  {
    title: '风险触发条件',
    content: '冻结金额超过授信余额30%，触发中高风险预警',
    details: [
      { label: '预警等级', value: '中高风险' },
      { label: '触发规则', value: '冻结比例≥30%' },
      { label: '建议措施', value: '立即启动专项核查' }
    ]
  }
];

export default {
  name: 'JudicialCheck',
  components: { ElTag },

  data() {
    return {
      loading: false,
      showDebug: false,
      sessionId: null,
      customDirection: '',
      directions: [],
      selectedDirections: [],
      debugInfo: '点击"启动核查"开始测试...\n',

      // 存储所有核查结果，用于多轮合并
      allFindings: [],
      actionPlan: [],
      customActions: [],

      // 记录核查流程的完整历史
      processHistory: [],
      currentRound: 0,

      schema: {
        title: '司法冻结预警核查',
        status: '待输入',
        progress: 10,
        step: 1,
        task: {
          id: 'TASK-' + new Date().toISOString().slice(0, 10).replace(/-/g, '') + '-001',
          customerName: 'XX制造有限公司',
          riskLevel: '中高风险'
        },
        timeline: [
          { id: 'step_1', title: '启动核查', status: 'pending', desc: '确认预警信息并启动核查' },
          { id: 'step_2', title: 'AI生成核查方向', status: 'pending', desc: 'LLM 动态生成核查方向' },
          { id: 'step_3', title: '用户选择核查方向', status: 'pending', desc: '选择需要核查的方向' },
          { id: 'step_4', title: '系统执行核查', status: 'pending', desc: '调用工具执行核查' },
          { id: 'step_5', title: '生成风险分析', status: 'pending', desc: '基于规则进行风险评估' },
          { id: 'step_6', title: '输出核查结论', status: 'pending', desc: '形成可导出的核查报告' }
        ],
        supplementHistory: [],
        pinned: [
          { label: '客户名称', value: 'XX制造有限公司' },
          { label: '冻结金额', value: '¥8,000,000' },
          { label: '授信余额', value: '¥20,000,000' }
        ],
        alertInfo: DEFAULT_ALERT_INFO,
        main: {
          type: 'initial',
          title: '',
          description: '',
          actions: [{ id: 'start', label: '启动核查', type: 'primary' }]
        },
        assistant: {
          suggestions: [
            '客户存在司法冻结预警，建议立即启动专项核查',
            '冻结金额800万，占授信余额40%，已达到中高风险阈值'
          ],
          risks: [{ level: 'medium', text: '客户主要结算账户被司法冻结' }],
          tools: [
            { name: '工商信息查询', status: '可调用' },
            { name: '司法公开信息查询', status: '可调用' },
            { name: '交易流水分析', status: '待授权' },
            { name: '关联关系图谱', status: '可调用' }
          ]
        }
      }
    };
  },

  computed: {
    statusType() {
      const s = this.schema.status;
      if (s.includes('完成') || s.includes('成功') || s.includes('提交')) return 'success';
      if (s.includes('失败') || s.includes('错误')) return 'danger';
      if (s.includes('确认') || s.includes('进行')) return 'primary';
      return 'info';
    },

    // 动态生成时间线 - 根据实际操作逐步显示
    dynamicTimeline() {
      const timeline = [];
      this.processHistory.forEach((record) => {
        timeline.push({
          title: record.title,
          desc: record.desc,
          status: record.status,
          timestamp: record.timestamp
        });
      });
      return timeline;
    }
  },

  methods: {
    log(msg) {
      const time = new Date().toLocaleTimeString();
      this.debugInfo += `[${time}] ${msg}\n`;
    },

    async handleAction(actionId) {
      if (actionId === 'start') await this.startSession();
      else if (actionId === 'confirm') await this.executeDirections();
      else if (actionId === 'continue') await this.continueAnalysis();
      else if (actionId === 'add_direction') await this.addSupplementDirection();
      else if (actionId === 'finalize') await this.finalizeDirectly();
      else if (actionId === 'new') this.resetSession();
      else if (actionId === 'generate_action_plan') await this.generateActionPlan();
      else if (actionId === 'add_custom_action') await this.addCustomAction();
      else if (actionId === 'submit') await this.submitFinal();
    },

    async startSession() {
      this.loading = true;
      this.log('🚀 启动核查会话...');

      const formData = {
        customer_name: 'XX制造有限公司',
        freeze_amount: 8000000,
        credit_balance: 20000000,
        freeze_ratio: 0.4,
        customer_type: '制造业',
        industry: '机械制造',
        freeze_court: '某市中级人民法院',
        case_type: '合同纠纷',
        alert_level: 'medium',
        alert_info: DEFAULT_ALERT_INFO
      };
      this.schema.task.customerName = formData.customer_name;
      this.schema.task.riskLevel = '中高风险';

      try {
        const response = await fetch(API_BASE + '/agent/handle', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action: 'start', form_data: formData })
        });
        const result = await response.json();
        this.log('📥 响应: ' + JSON.stringify(result).substring(0, 300) + '...');

        this.sessionId = result.session_id;
        this.directions = result.payload.directions || [];

        this.schema.status = '选择方向';
        this.schema.progress = 30;
        const now = new Date().toLocaleTimeString();
        this.schema.timeline[0] = { id: 'step_1', title: '启动核查', status: 'done', desc: '已确认预警信息并启动核查', timestamp: now };
        this.schema.timeline[1] = { id: 'step_2', title: 'AI生成核查方向', status: 'done', desc: '生成了 ' + this.directions.length + ' 个方向', timestamp: now };
        this.schema.timeline[2] = { id: 'step_3', title: '用户选择核查方向', status: 'active', desc: '请选择需要核查的方向', timestamp: null };
        this.schema.timeline[3] = { id: 'step_4', title: '系统执行核查', status: 'pending', desc: '等待选择方向后执行', timestamp: null };

        // 记录到流程历史
        this.processHistory = [
          { title: '启动核查', desc: '已确认预警信息并启动核查', status: 'done', timestamp: now },
          { title: 'AI生成核查方向', desc: '生成了 ' + this.directions.length + ' 个方向', status: 'done', timestamp: now },
          { title: '用户选择核查方向', desc: '请选择需要核查的方向', status: 'active', timestamp: null }
        ];

        this.schema.pinned = [
          { label: '会话ID', value: this.sessionId.substring(0, 8) + '...' },
          { label: '冻结金额', value: '¥' + formData.freeze_amount.toLocaleString() },
          { label: '授信余额', value: '¥' + formData.credit_balance.toLocaleString() }
        ];

        this.schema.alertInfo = formData.alert_info;

        const llmCount = this.directions.filter(d => d.source === 'llm_generated').length;
        this.schema.main = {
          type: 'form',
          title: '请选择风险核查方向',
          description: 'AI 生成了 ' + this.directions.length + ' 个方向，其中 ' + llmCount + ' 个来自 LLM',
          actions: [{ id: 'confirm', label: '确认并执行', type: 'primary' }]
        };

        this.schema.assistant.suggestions = [
          '已生成 ' + this.directions.length + ' 个核查方向',
          '其中 ' + llmCount + ' 个由 LLM 动态生成',
          '建议优先选择高优先级方向进行核查'
        ];
        this.schema.assistant.risks = [{ level: 'medium', text: '客户存在司法冻结预警' }];

        this.log('✅ 会话启动成功: ' + this.sessionId);
      } catch (error) {
        this.log('❌ 错误: ' + error.message);
        this.schema.status = '错误';
      } finally {
        this.loading = false;
      }
    },

    async executeDirections() {
      if (this.selectedDirections.length === 0) {
        this.log('⚠️ 请至少选择一个方向');
        return;
      }

      this.loading = true;
      this.log('🎯 执行方向: ' + this.selectedDirections.join(', '));

      const now1 = new Date().toLocaleTimeString();

      try {
        const response = await fetch(API_BASE + '/agent/handle', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            action: 'select_directions',
            session_id: this.sessionId,
            form_data: { selected_direction_ids: this.selectedDirections }
          })
        });
        const result = await response.json();

        // 合并新的核查结果到历史记录
        if (result.payload && result.payload.findings) {
          this.allFindings = [...this.allFindings, ...result.payload.findings];
          this.log('📊 累计核查结果: ' + this.allFindings.length + ' 条');
        }

        const now2 = new Date().toLocaleTimeString();

        // 记录到流程历史
        if (this.currentRound > 0) {
          this.processHistory.push({
            title: `第${this.currentRound}轮补充核查`,
            desc: `已选择 ${this.selectedDirections.length} 个方向`,
            status: 'done',
            timestamp: now1
          });
        } else {
          this.processHistory.push(
            { title: '初始方向选择', desc: `已选择 ${this.selectedDirections.length} 个方向`, status: 'done', timestamp: now1 },
            { title: '系统执行核查', desc: '已完成工具调用', status: 'done', timestamp: now2 }
          );
        }

        this.log('🔍 进行风险评估...');
        const finalizeResult = await fetch(API_BASE + '/agent/handle', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action: 'finalize', session_id: this.sessionId })
        });
        const finalizeData = await finalizeResult.json();
        this.log('📥 评估结果: ' + finalizeData.payload.risk_level);

        this.schema.status = '已完成';
        this.schema.progress = 100;

        const now3 = new Date().toLocaleTimeString();

        if (!(this.currentRound > 0)) {
          this.processHistory.push(
            { title: '生成风险分析', desc: '已完成风险评估', status: 'done', timestamp: now3 },
            { title: '输出核查结论', desc: '形成核查报告', status: 'done', timestamp: now3 }
          );
        }

        const riskLevel = finalizeData.payload.risk_level;
        this.schema.task.riskLevel = riskLevel === 'high' ? '高风险' : riskLevel === 'medium' ? '中风险' : '低风险';

        this.schema.pinned = [
          { label: '会话ID', value: this.sessionId.substring(0, 8) + '...' },
          { label: '风险等级', value: riskLevel.toUpperCase() },
          { label: '得分', value: finalizeData.payload.score }
        ];

        this.actionPlan = finalizeData.payload.actions || ['暂停新增授信', '加强账户监控'];

        this.schema.main = {
          type: 'analysis_result',
          title: '核查分析结果',
          description: '基于选定的核查方向已完成分析',
          cards: [
            { title: '综合风险评估', level: riskLevel, content: finalizeData.payload.summary },
            { title: '判定依据', level: 'medium', content: finalizeData.payload.judgement?.basis || '基于规则引擎评估' },
            { title: '建议措施', level: 'low', content: this.actionPlan.slice(0, 2).join('；') || '常规监控' }
          ],
          table: {
            columns: ['检查项', '结果', '建议'],
            rows: [
              ['综合风险', riskLevel.toUpperCase(), this.actionPlan[0] || '无'],
              ['风险得分', finalizeData.payload.score, '基于规则评分'],
              ['触发规则', finalizeData.payload.matched_rules?.length || 0, '条规则触发']
            ]
          },
          actions: [
            { id: 'generate_action_plan', label: '📋 生成行动计划建议', type: 'primary' },
            { id: 'continue', label: '🔍 推荐进一步核查', type: 'default' },
            { id: 'new', label: '🔄 新会话', type: 'default' }
          ]
        };

        this.schema.assistant.suggestions = ['核查完成', '综合风险等级: ' + riskLevel];
        this.schema.assistant.risks = [{ level: riskLevel, text: '最终风险等级: ' + riskLevel }];

        this.log('✅ 核查完成 - executeDirections');
      } catch (error) {
        this.log('❌ 错误: ' + error.message);
      } finally {
        this.loading = false;
      }
    },

    async continueAnalysis() {
      this.loading = true;
      this.log('🔍 继续深度核查...');

      try {
        const response = await fetch(API_BASE + '/agent/handle', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            action: 'request_next_directions',
            session_id: this.sessionId
          })
        });
        const result = await response.json();

        if (result.payload && result.payload.directions) {
          const newDirs = result.payload.directions;
          const existingIds = new Set(this.directions.map(d => d.id));
          const uniqueNewDirs = newDirs.filter(d => !existingIds.has(d.id));

          this.currentRound++;

          if (uniqueNewDirs.length > 0) {
            this.directions = [...this.directions, ...uniqueNewDirs];
            this.log('✅ 新增补充方向: ' + uniqueNewDirs.length + ' 个');
          }
          this.selectedDirections = [];

          this.schema.status = '选择方向';
          this.schema.progress = 60;

          const llmCount = uniqueNewDirs.filter(d => d.source === 'llm_generated').length;
          this.schema.main = {
            type: 'form',
            title: '补充核查方向',
            description: '基于初步分析，AI 建议补充 ' + uniqueNewDirs.length + ' 个核查方向，其中 ' + llmCount + ' 个来自 LLM',
            actions: [
              { id: 'confirm', label: '确认并执行', type: 'primary' },
              { id: 'finalize', label: '直接生成报告', type: 'default' }
            ]
          };

          this.schema.assistant.suggestions = ['已生成补充核查方向', '建议继续深入核查以获取更全面的风险评估'];

          this.log('✅ 补充方向生成: ' + uniqueNewDirs.length + ' 个');
        }
      } catch (error) {
        this.log('⚠️ API调用失败: ' + error.message);
      } finally {
        this.loading = false;
      }
    },

    async addSupplementDirection() {
      this.currentRound++;
      this.schema.status = '选择方向';
      this.schema.progress = 60;
      this.selectedDirections = [];

      this.schema.main = {
        type: 'form',
        title: '补充核查方向',
        description: '请从已有方向中选择补充核查项，或添加自定义方向',
        actions: [
          { id: 'confirm', label: '确认并执行', type: 'primary' },
          { id: 'finalize', label: '直接生成报告', type: 'default' }
        ]
      };

      this.schema.assistant.suggestions = ['可勾选之前未选择的核查方向', '或使用下方输入框添加自定义核查方向'];
      this.log('✅ 进入补充核查模式');
    },
    },

    async finalizeDirectly() {
      this.loading = true;
      this.log('📋 直接生成最终报告...');

      try {
        const finalizeResult = await fetch(API_BASE + '/agent/handle', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action: 'finalize', session_id: this.sessionId })
        });
        const result = await finalizeResult.json();

        const riskLevel = result.payload.risk_level;
        const now = new Date().toLocaleTimeString();
        this.schema.status = '已完成';
        this.schema.progress = 100;

        // 记录到流程历史
        if (this.currentRound > 0) {
          this.processHistory.push({
            title: `第${this.currentRound}轮补充核查`,
            desc: `已选择 ${this.selectedDirections.length} 个方向`,
            status: 'done',
            timestamp: now
          });
        } else {
          this.processHistory.push(
            { title: '生成风险分析', desc: '已完成风险评估', status: 'done', timestamp: now },
            { title: '输出核查结论', desc: '形成核查报告', status: 'done', timestamp: now }
          );
        }

        this.schema.task.riskLevel = riskLevel === 'high' ? '高风险' : riskLevel === 'medium' ? '中风险' : '低风险';

        this.schema.pinned = [
          { label: '会话ID', value: this.sessionId.substring(0, 8) + '...' },
          { label: '风险等级', value: riskLevel.toUpperCase() },
          { label: '得分', value: result.payload.score }
        ];

        this.schema.main = {
          type: 'analysis_result',
          title: '核查分析结果',
          description: '基于选定的核查方向已完成分析',
          cards: [
            { title: '综合风险评估', level: riskLevel, content: result.payload.summary },
            { title: '判定依据', level: 'medium', content: result.payload.judgement?.basis || '基于规则引擎评估' },
            { title: '建议措施', level: 'low', content: (result.payload.actions || []).slice(0, 2).join('；') || '常规监控' }
          ],
          table: {
            columns: ['检查项', '结果', '建议'],
            rows: [
              ['综合风险', riskLevel.toUpperCase(), result.payload.actions?.[0] || '无'],
              ['风险得分', result.payload.score, '基于规则评分'],
              ['触发规则', result.payload.matched_rules?.length || 0, '条规则触发']
            ]
          },
          actions: [
            { id: 'continue', label: '🔍 推荐进一步核查', type: 'primary' },
            { id: 'add_direction', label: '➕ 补充核查方向', type: 'default' },
            { id: 'new', label: '🔄 新会话', type: 'default' }
          ]
        };

        this.schema.assistant.suggestions = ['核查完成', '综合风险等级: ' + riskLevel];
        this.schema.assistant.risks = [{ level: riskLevel, text: '最终风险等级: ' + riskLevel }];

        this.log('✅ 报告生成完成 - finalizeDirectly');
      } catch (error) {
        this.log('❌ 错误: ' + error.message);
      } finally {
        this.loading = false;
      }
    },

    // 生成行动计划建议
    async generateActionPlan() {
      this.loading = true;
      this.log('📋 生成行动计划建议...');

      try {
        const mockActionPlan = [
          '暂停新增授信审批',
          '加强账户资金监控',
          '要求客户提供资金证明',
          '评估替代结算账户可行性'
        ];
        this.actionPlan = [...this.actionPlan, ...mockActionPlan];

        this.schema.main = {
          type: 'action_plan',
          title: '行动计划建议',
          description: '以下是基于核查结果生成的行动计划建议，您可以根据实际情况进行调整或补充',
          actionPlan: this.actionPlan,
          customActions: this.customActions,
          actions: [
            { id: 'add_custom_action', label: '➕ 补充行动计划', type: 'default' },
            { id: 'submit', label: '✅ 提交完成核查', type: 'primary' }
          ]
        };

        this.schema.assistant.suggestions = ['请审查以下行动计划', '可根据实际情况进行调整'];
        this.log('✅ 行动计划已生成: ' + this.actionPlan.length + ' 条');
      } catch (error) {
        this.log('❌ 生成行动计划失败: ' + error.message);
      } finally {
        this.loading = false;
      }
    },

    // 添加自定义行动计划
    async addCustomAction() {
      const newAction = prompt('请输入要补充的行动计划：');
      if (newAction && newAction.trim()) {
        this.customActions.push(newAction.trim());
        this.schema.main = {
          type: 'action_plan',
          title: '行动计划建议',
          description: '以下是基于核查结果生成的行动计划建议，您可以根据实际情况进行调整或补充',
          actionPlan: this.actionPlan,
          customActions: this.customActions,
          actions: [
            { id: 'add_custom_action', label: '➕ 补充行动计划', type: 'default' },
            { id: 'submit', label: '✅ 提交完成核查', type: 'primary' }
          ]
        };
        this.log('➕ 已添加自定义行动计划: ' + newAction);
      }
    },

    // 提交完成核查
    async submitFinal() {
      this.loading = true;
      this.log('✅ 提交核查结果...');

      try {
        const now = new Date().toLocaleTimeString();
        this.schema.status = '已提交';
        this.schema.progress = 100;
        this.schema.main = {
          type: 'final_result',
          title: '核查完成',
          description: '核查结果已成功提交',
          cards: this.schema.main.cards || [],
          actionPlan: [...this.actionPlan, ...this.customActions],
          actions: [
            { id: 'new', label: '🔄 新会话', type: 'primary' }
          ]
        };

        this.processHistory.push({
          title: '核查报告已提交',
          desc: '所有核查结果和行动计划已保存',
          status: 'done',
          timestamp: now
        });

        this.schema.assistant.suggestions = ['核查已提交完成', '可点击"新会话"开始新的核查'];
        this.log('✅ 核查提交完成');
      } catch (error) {
        this.log('❌ 提交失败: ' + error.message);
      } finally {
        this.loading = false;
      }
    },

    toggleDirection(id) {
      const idx = this.selectedDirections.indexOf(id);
      if (idx > -1) {
        this.selectedDirections.splice(idx, 1);
      } else {
        this.selectedDirections.push(id);
      }
      this.log('📌 已选择方向: ' + this.selectedDirections.length + ' 个');
    },

    addCustomDirection() {
      if (!this.customDirection.trim()) return;
      const newId = 'custom_' + Date.now();
      this.directions.push({
        id: newId,
        title: this.customDirection.substring(0, 30),
        category: 'custom',
        priority: 'medium',
        description: this.customDirection,
        source: 'custom',
        rationale: '用户自定义添加'
      });
      this.selectedDirections.push(newId);
      this.log('➕ 添加自定义方向: ' + this.customDirection.substring(0, 30));
      this.customDirection = '';
    },

    isNewDirection(id) {
      if (!this.schema.supplementHistory || this.schema.supplementHistory.length === 0) return false;
      const lastRound = this.schema.supplementHistory[this.schema.supplementHistory.length - 1];
      const dir = this.directions.find(d => d.id === id);
      if (!dir) return false;
      return lastRound.directions.some(d => d.includes(dir.title));
    },

    showDirectionDetail(dir) {
      const detailContent = `
        <div class="detail-card">
          <div class="detail-header">
            <div class="detail-title">${dir.title}</div>
          </div>
          <div class="detail-body">
            <div class="detail-row">
              <span class="detail-label">优先级</span>
              <span class="detail-badge ${dir.priority}">${dir.priority.toUpperCase()}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">来源</span>
              <span class="detail-value">${dir.source === 'llm_generated' ? '🤖 LLM生成' : '📋 规则配置'}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">描述</span>
              <p class="detail-desc">${dir.description || '暂无描述'}</p>
            </div>
            ${dir.rationale ? `
            <div class="detail-row">
              <span class="detail-label">推荐理由</span>
              <p class="detail-rationale">💡 ${dir.rationale}</p>
            </div>` : ''}
          </div>
        </div>
      `;

      ElMessageBox.alert(detailContent, '', {
        dangerouslyUseHTMLString: true,
        confirmButtonText: '关闭',
        customClass: 'direction-detail-dialog',
        showClose: true,
        center: false
      });
    },

    goBack() {
      if (this.schema.step > 1) this.schema.step--;
    },

    resetSession() {
      this.schema.alertInfo = [];
      this.sessionId = null;
      this.directions = [];
      this.selectedDirections = [];
      this.customDirection = '';
      this.allFindings = [];
      this.actionPlan = [];
      this.customActions = [];
      this.processHistory = [];
      this.currentRound = 0;
      this.debugInfo = '点击"启动核查"开始测试...\n';

      this.schema = {
        title: '司法冻结预警核查',
        status: '待输入',
        progress: 10,
        step: 1,
        task: {
          id: 'TASK-' + new Date().toISOString().slice(0, 10).replace(/-/g, '') + '-001',
          customerName: 'XX制造有限公司',
          riskLevel: '中高风险'
        },
        timeline: [
          { id: 'step_1', title: '启动核查', status: 'pending', desc: '确认预警信息并启动核查' },
          { id: 'step_2', title: 'AI生成核查方向', status: 'pending', desc: 'LLM 动态生成核查方向' },
          { id: 'step_3', title: '用户选择核查方向', status: 'pending', desc: '选择需要核查的方向' },
          { id: 'step_4', title: '系统执行核查', status: 'pending', desc: '调用工具执行核查' },
          { id: 'step_5', title: '生成风险分析', status: 'pending', desc: '基于规则进行风险评估' },
          { id: 'step_6', title: '输出核查结论', status: 'pending', desc: '形成可导出的核查报告' }
        ],
        supplementHistory: [],
        pinned: [
          { label: '客户名称', value: 'XX制造有限公司' },
          { label: '冻结金额', value: '¥8,000,000' },
          { label: '授信余额', value: '¥20,000,000' }
        ],
        alertInfo: DEFAULT_ALERT_INFO,
        main: {
          type: 'initial',
          title: '',
          description: '',
          actions: [{ id: 'start', label: '启动核查', type: 'primary' }]
        },
        assistant: {
          suggestions: [
            '客户存在司法冻结预警，建议立即启动专项核查',
            '冻结金额800万，占授信余额40%，已达到中高风险阈值'
          ],
          risks: [{ level: 'medium', text: '客户主要结算账户被司法冻结' }],
          tools: [
            { name: '工商信息查询', status: '可调用' },
            { name: '司法公开信息查询', status: '可调用' },
            { name: '交易流水分析', status: '待授权' },
            { name: '关联关系图谱', status: '可调用' }
          ]
        }
      };
    },

    exportReport() {
      this.log('📄 导出报告...');
    }
  }
};
</script>

<style scoped>
.app-shell {
  min-height: 100vh;
  background: #f5f7fa;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  color: #1f2937;
}

.header {
  position: sticky;
  top: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18px 24px;
  background: #fff;
  border-bottom: 1px solid #e5e7eb;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.05);
}

.header-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.header h1 {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
}

.sub-title {
  margin-top: 4px;
  font-size: 13px;
  color: #6b7280;
}

.header-actions {
  display: flex;
  gap: 8px;
}

.progress-bar {
  height: 3px;
  background: #e5e7eb;
}

.progress-fill {
  height: 100%;
  background: #409eff;
  transition: width 0.3s;
}

.layout {
  display: flex;
  min-height: calc(100vh - 90px);
}

.left-panel {
  width: 260px;
  flex-shrink: 0;
  padding: 20px;
  background: #fafafa;
  border-right: 1px solid #e5e7eb;
}

.main-panel {
  flex: 1;
  padding: 24px;
  overflow-y: auto;
  padding-bottom: 80px;
}

.right-panel {
  width: 300px;
  flex-shrink: 0;
  padding: 20px;
  background: #fff;
  border-left: 1px solid #e5e7eb;
  overflow-y: auto;
}

.panel-title {
  font-size: 14px;
  font-weight: 700;
  margin-bottom: 16px;
}

/* Timeline */
.dynamic-timeline {
  display: flex;
  flex-direction: column;
}

.timeline-item {
  padding: 12px 0;
  padding-left: 20px;
  border-left: 2px solid #e5e7ed;
  position: relative;
  margin-left: 8px;
}

.timeline-item::before {
  content: '';
  position: absolute;
  left: -5px;
  top: 16px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #dcdfe6;
}

.timeline-item.done {
  border-color: #67c23a;
}

.timeline-item.done::before {
  background: #67c23a;
}

.timeline-item.active {
  border-color: #409eff;
}

.timeline-item.active::before {
  background: #409eff;
  box-shadow: 0 0 8px rgba(64, 158, 255, 0.4);
}

.timeline-title {
  font-size: 14px;
  font-weight: 600;
}

.timeline-desc {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.timeline-time {
  font-size: 11px;
  color: #c0c4cc;
  margin-top: 4px;
}

/* Card */
.card {
  background: #fff;
  border-radius: 12px;
  border: 1px solid #e5e7eb;
  margin-bottom: 16px;
  overflow: hidden;
}

.card-header {
  padding: 14px 16px;
  border-bottom: 1px solid #e5e7eb;
  font-weight: 600;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-body {
  padding: 16px;
}

/* Alert */
.alert-merged {
  background: #fef0f0;
  border-left: 3px solid #f56c6c;
  border-radius: 8px;
  padding: 16px;
}

.alert-main-title {
  font-weight: 600;
  color: #f56c6c;
  font-size: 14px;
  margin-bottom: 8px;
}

.alert-main-content {
  font-size: 13px;
  color: #606266;
  line-height: 1.5;
  margin-bottom: 12px;
}

.alert-details-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
}

.alert-detail-box {
  background: #fff;
  border-radius: 6px;
  padding: 8px 12px;
}

.alert-detail-label {
  display: block;
  font-size: 11px;
  color: #909399;
  margin-bottom: 4px;
}

.alert-detail-value {
  display: block;
  font-size: 12px;
  color: #1f2937;
  font-weight: 500;
}

.alert-detail-value.highlight {
  color: #f56c6c;
}

/* Runtime */
.runtime-title {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 4px;
}

.runtime-desc {
  font-size: 13px;
  color: #909399;
  margin-bottom: 16px;
}

/* Selection summary */
.selection-summary {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 14px;
  background: #f5f7fa;
  border-radius: 6px;
  margin-bottom: 16px;
  font-size: 13px;
  color: #606266;
}

.selection-summary .count {
  font-weight: 600;
  color: #409eff;
}

/* Direction Grid */
.direction-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.direction-card {
  padding: 14px;
  border: 2px solid #e5e7ed;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  position: relative;
  background: #fff;
}

.direction-card:hover {
  border-color: #409eff;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.15);
}

.direction-card.selected {
  border-color: #409eff;
  background: #e6f7ff;
  box-shadow: 0 2px 12px rgba(64, 158, 255, 0.2);
}

.direction-card.selected::after {
  content: '✓';
  position: absolute;
  top: 8px;
  right: 8px;
  width: 20px;
  height: 20px;
  background: #409eff;
  color: #fff;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: bold;
}

.direction-card.new-item {
  border-color: #67c23a;
  background: #f0f9ff;
}

.direction-card.new-item::before {
  content: 'NEW';
  position: absolute;
  top: -8px;
  left: 8px;
  background: #67c23a;
  color: #fff;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: bold;
}

.direction-card-header {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
}

.direction-card-title {
  font-weight: 600;
  font-size: 13px;
  flex: 1;
  line-height: 1.3;
}

.direction-card-info {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 18px;
  height: 18px;
  background: #e5e7ed;
  color: #909399;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  cursor: pointer;
  transition: all 0.2s;
}

.direction-card-info:hover {
  background: #409eff;
  color: #fff;
}

.direction-card.selected .direction-card-info {
  right: 32px;
}

.direction-card-badges {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
  margin-top: 8px;
}

.direction-card-badge {
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 500;
}

.direction-card-badge.high {
  background: #fef0f0;
  color: #f56c6c;
}

.direction-card-badge.medium {
  background: #fdf6ec;
  color: #e6a23c;
}

.direction-card-badge.low {
  background: #f0f9f0;
  color: #67c23a;
}

.direction-card-badge.llm {
  background: #e6f4ff;
  color: #409eff;
}

.direction-card-badge.rule {
  background: #f5f5f5;
  color: #909399;
}

/* Custom area */
.custom-area {
  margin-top: 16px;
  padding: 14px;
  background: #fafafa;
  border-radius: 8px;
}

.custom-area textarea {
  width: 100%;
  border: 1px solid #e5e7ed;
  border-radius: 6px;
  padding: 10px;
  font-size: 13px;
  resize: vertical;
  min-height: 60px;
  font-family: inherit;
}

.custom-area textarea:focus {
  outline: none;
  border-color: #409eff;
}

/* Action Plan */
.action-plan-container {
  padding: 16px;
}

.action-plan-section {
  margin-bottom: 24px;
}

.action-plan-section .section-title {
  font-weight: 600;
  font-size: 14px;
  margin-bottom: 12px;
  color: #1f2937;
}

.action-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.action-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px;
  background: #f5f7fa;
  border-radius: 8px;
}

.action-item.custom {
  background: #e6f7ff;
  border-left: 3px solid #409eff;
}

.action-number {
  width: 24px;
  height: 24px;
  background: #409eff;
  color: #fff;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  flex-shrink: 0;
}

.action-text {
  flex: 1;
  font-size: 13px;
  line-height: 1.5;
}

/* Final Result */
.final-result-container {
  padding: 16px;
}

.result-summary {
  text-align: center;
  padding: 40px 20px;
  background: #f0f9ff;
  border-radius: 12px;
  margin-bottom: 24px;
}

.success-icon {
  font-size: 48px;
  margin-bottom: 16px;
}

.success-title {
  font-size: 18px;
  font-weight: 600;
  color: #1f2937;
  margin-bottom: 8px;
}

.success-desc {
  font-size: 14px;
  color: #606266;
}

.result-detail {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.detail-section .section-title {
  font-weight: 600;
  font-size: 14px;
  margin-bottom: 12px;
  color: #1f2937;
}

/* Result cards */
.result-cards {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.result-card {
  padding: 14px;
  background: #fafafa;
  border-radius: 8px;
}

.result-card-title {
  font-weight: 600;
  font-size: 14px;
  margin-bottom: 8px;
  display: flex;
  justify-content: space-between;
}

.result-card p {
  font-size: 13px;
  color: #606266;
  line-height: 1.5;
}

/* Result Table */
.result-table {
  width: 100%;
  border-collapse: collapse;
  margin-top: 16px;
}

.result-table th,
.result-table td {
  padding: 10px 12px;
  border: 1px solid #e5e7eb;
  text-align: left;
  font-size: 13px;
}

.result-table th {
  background: #fafafa;
  font-weight: 600;
}

/* Initial State */
.initial-state {
  text-align: center;
  padding: 60px 40px;
}

.initial-icon {
  font-size: 64px;
  margin-bottom: 20px;
}

.initial-title {
  font-size: 20px;
  font-weight: 600;
  color: #1f2937;
  margin-bottom: 12px;
}

.initial-desc {
  font-size: 14px;
  color: #909399;
}

/* Right Panel */
.suggestion-item {
  padding: 12px;
  background: #fafafa;
  border-radius: 8px;
  font-size: 12px;
  line-height: 1.6;
  margin-bottom: 8px;
}

.risk-alert {
  padding: 10px 12px;
  border-radius: 6px;
  font-size: 12px;
  margin-bottom: 8px;
}

.risk-alert.high {
  background: #fef0f0;
  color: #f56c6c;
  border-left: 3px solid #f56c6c;
}

.risk-alert.medium {
  background: #fdf6ec;
  color: #e6a23c;
  border-left: 3px solid #e6a23c;
}

.risk-alert.low {
  background: #f0f9f0;
  color: #67c23a;
  border-left: 3px solid #67c23a;
}

.tool-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 0;
  border-bottom: 1px solid #f0f0f0;
  font-size: 13px;
}

.tool-row:last-child {
  border-bottom: none;
}

/* Buttons */
.btn {
  padding: 8px 16px;
  border: 1px solid #dcdfe6;
  border-radius: 6px;
  background: #fff;
  font-size: 13px;
  cursor: pointer;
}

.btn:hover {
  border-color: #409eff;
  color: #409eff;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-primary {
  background: #409eff;
  border-color: #409eff;
  color: #fff;
}

.btn-primary:hover {
  background: #66b1ff;
  border-color: #66b1ff;
  color: #fff;
}

/* Footer */
.footer {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  padding: 14px 24px;
  background: #fff;
  border-top: 1px solid #e5e7eb;
  display: flex;
  justify-content: space-between;
  z-index: 100;
}

.footer > div {
  display: flex;
  gap: 8px;
}

/* Empty state */
.empty-state {
  text-align: center;
  padding: 40px;
  color: #909399;
}

/* Debug Panel */
.debug-panel {
  background: #1a1a2e;
  color: #e5e7eb;
  padding: 14px;
  border-radius: 8px;
  font-size: 12px;
  font-family: monospace;
  max-height: 200px;
  overflow: auto;
  white-space: pre-wrap;
  margin-top: 16px;
}

/* Direction Detail Dialog (global) */
:deep(.direction-detail-dialog) {
  border-radius: 12px;
}

:deep(.direction-detail-dialog .el-message-box__header) {
  padding: 0;
}

:deep(.direction-detail-dialog .el-message-box__title) {
  display: none;
}

:deep(.direction-detail-dialog .el-message-box__content) {
  padding: 0;
}

:deep(.direction-detail-dialog .el-message-box__btns) {
  padding: 16px 20px;
  border-top: 1px solid #e5e7eb;
}
</style>

<style>
/* Detail dialog inner styles (must be global for dangerouslyUseHTMLString) */
.detail-card {
  background: #fff;
  border-radius: 12px;
  overflow: hidden;
}

.detail-header {
  padding: 16px 20px;
  background: #fafafa;
  border-bottom: 1px solid #e5e7eb;
}

.detail-title {
  font-size: 16px;
  font-weight: 600;
  color: #1f2937;
}

.detail-body {
  padding: 20px;
}

.detail-row {
  margin-bottom: 16px;
}

.detail-row:last-child {
  margin-bottom: 0;
}

.detail-label {
  display: block;
  font-size: 12px;
  color: #909399;
  margin-bottom: 6px;
}

.detail-value {
  font-size: 13px;
  color: #1f2937;
}

.detail-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 500;
}

.detail-badge.high {
  background: #fef0f0;
  color: #f56c6c;
}

.detail-badge.medium {
  background: #fdf6ec;
  color: #e6a23c;
}

.detail-badge.low {
  background: #f0f9f0;
  color: #67c23a;
}

.detail-desc {
  margin-top: 6px;
  font-size: 13px;
  color: #606266;
  line-height: 1.6;
}

.detail-rationale {
  margin-top: 6px;
  font-size: 13px;
  color: #409eff;
  line-height: 1.6;
}
</style>
