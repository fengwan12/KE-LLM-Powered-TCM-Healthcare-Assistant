<template>
  <!-- 给最外层容器绑定 theme 类，让样式基于容器生效 -->
  <div class="modern-chat-container" :class="settings.theme">
    <!-- 顶部导航栏 -->
    <div class="modern-header">
      <div class="header-content">
        <div class="logo-section">
          <div class="logo">
            <span class="logo-icon">🌿</span>
            <span class="logo-text">中医药健康助手</span>
          </div>
          <div class="header-subtitle">智能养生 · 辨证调理 · 守护健康</div>
        </div>
        <div class="header-actions">
          <div class="session-info" v-if="currentSessionId">
            <span class="session-id">会话ID: {{ currentSessionId }}</span>
            <span v-if="contextMemory > 0" class="context-badge">
              💭 记住{{ contextMemory }}条对话
            </span>
          </div>
          <div class="theme-toggle" @click="toggleTheme">
            <span v-if="settings.theme === 'light'">🌙</span>
            <span v-else>☀️</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 聊天主体区域 -->
    <div class="modern-chat-main">
      <!-- 左侧侧边栏 -->
      <div class="modern-sidebar">
        <div class="sidebar-header">
          <h3>导航</h3>
        </div>
        <div class="sidebar-item active" @click="newChat">
          <span class="icon">💬</span>
          <span class="item-text">新对话</span>
        </div>
        <div class="sidebar-item" @click="showHistory = true">
          <span class="icon">📚</span>
          <span class="item-text">历史记录</span>
        </div>
        <div class="sidebar-item" @click="showSettings = true">
          <span class="icon">⚙️</span>
          <span class="item-text">设置</span>
        </div>
        <div class="sidebar-item" @click="showSessions = true">
          <span class="icon">🗂️</span>
          <span class="item-text">会话管理</span>
        </div>
      </div>

      <!-- 聊天内容区 -->
      <div class="modern-chat-content" ref="chatContentRef">
        <!-- 欢迎消息 -->
        <div class="message-wrapper assistant" id="welcome-message">
          <div class="message-avatar assistant-avatar">
            <span>医</span>
          </div>
          <div class="message-bubble assistant-bubble">
            <div class="message-text">
              <h3>您好！我是中医药健康助手</h3>
              <p>我可以为您解答养生、食疗、穴位按摩等中医健康问题。</p>
              <div class="feature-list">
                <div class="feature-item">💾 完整的对话历史记录</div>
                <div class="feature-item">💭 智能上下文记忆（最多3轮对话）</div>
                <div class="feature-item">🔍 点击历史记录可跳转到对应位置</div>
                <div class="feature-item">📋 支持复制助手回答</div>
              </div>
              <p><strong>当前会话ID:</strong> {{ currentSessionId }}</p>
            </div>
          </div>
        </div>

        <!-- 聊天记录列表 -->
        <div 
          v-for="(msg, index) in messageList" 
          :key="msg.id || index" 
          :id="msg.id"
          :class="['message-wrapper', msg.type === 'user' ? 'user' : 'assistant']"
        >
          <template v-if="msg.type === 'user'">
            <div class="message-bubble user-bubble">
              <div class="message-text">{{ msg.content }}</div>
              <div class="message-time">{{ formatMessageTime(msg) }}</div>
            </div>
            <div class="message-avatar user-avatar">
              <span>您</span>
            </div>
          </template>
          <template v-else>
            <div class="message-avatar assistant-avatar">
              <span>医</span>
            </div>
            <div class="message-bubble assistant-bubble">
              <div 
                class="message-text" 
                v-html="formatMessageContent(msg.content)"
              ></div>
              <div class="message-actions">
                <button 
                  class="action-btn copy-btn" 
                  @click="copyMessage(msg.content)"
                  title="复制回答"
                >
                  📋
                </button>
              </div>
              <div class="message-time">{{ formatMessageTime(msg) }}</div>
            </div>
          </template>
        </div>

        <!-- 加载中状态 -->
        <div v-if="loading" class="message-wrapper assistant">
          <div class="message-avatar assistant-avatar">
            <span>医</span>
          </div>
          <div class="message-bubble assistant-bubble typing">
            <div class="typing-container">
              <span class="typing-text">正在思考中</span>
              <div class="typing-dots">
                <span class="typing-dot"></span>
                <span class="typing-dot"></span>
                <span class="typing-dot"></span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 底部输入区 -->
    <div class="modern-input-area">
      <!-- 添加快捷问题面板 -->
    <div class="quick-questions-panel">
      <div class="quick-questions-header" @click="toggleQuickQuestions">
        <span class="quick-title">试试问这些：</span>
        <button class="quick-toggle">
          {{ isQuickQuestionsExpanded ? '收起' : '展开' }}
        </button>
    </div>
    <div v-if="isQuickQuestionsExpanded" class="quick-questions-grid">
      <button 
        v-for="(question, index) in quickQuestions" 
        :key="index"
        class="quick-question-btn"
        @click="selectQuickQuestion(question)"
      >
        {{ question }}
      </button>
    </div>
  </div>
      
      <div class="input-container">
        <el-input
          v-model="inputQuestion"
          type="textarea"
          :rows="2"
          placeholder="请输入您的问题，按 Enter 发送，Shift + Enter 换行..."
          @keydown.enter.prevent="handleEnter"
          resize="none"
          class="modern-textarea"
        />
        <el-button 
          type="primary" 
          @click="sendMessage" 
          :disabled="loading || !inputQuestion.trim()"
          class="send-btn"
        >
          <span>发送</span>
          <span class="send-icon">➤</span>
        </el-button>
      </div>
      <div class="input-tip">
        <span>温馨提示：本助手提供养生调理建议，不替代专业医疗诊断。如有急症请及时就医。</span>
      </div>
    </div>

    <!-- 历史记录弹窗 -->
    <el-dialog 
      v-model="showHistory" 
      title="历史记录" 
      width="600px"
      class="history-dialog"
    >
      <div class="dialog-content">
        <div v-if="conversationHistory.length === 0" class="empty-history">
          <div class="empty-icon">📚</div>
          <div class="empty-text">当前会话暂无历史记录</div>
        </div>
        <div 
          v-for="(record, idx) in conversationHistory" 
          :key="idx" 
          class="history-record"
          :class="{ 'clickable': record.messageId }"
          @click="record.messageId ? scrollToMessage(record.messageId) : null"
        >
          <div class="history-question">
            <strong>您问：</strong>{{ record.question }}
            <span v-if="record.messageId" class="jump-link">点击跳转 ↗</span>
          </div>
          <div class="history-answer">
            <strong>回答：</strong>{{ record.answer_short }}
          </div>
          <div class="history-time">{{ record.time_str }}</div>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="clearCurrentHistory" type="danger" plain>
            清空历史
          </el-button>
          <el-button @click="showHistory = false">
            关闭
          </el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 会话管理弹窗 -->
    <el-dialog v-model="showSessions" title="会话管理" width="700px">
      <div class="dialog-content">
        <el-table :data="sessionsList" style="width: 100%" class="sessions-table">
          <el-table-column prop="session_id" label="会话ID" width="150">
            <template #default="scope">
              <code>{{ scope.row.session_id }}</code>
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="150" />
          <el-table-column prop="history_count" label="历史数" width="80" />
          <el-table-column prop="context_turns" label="上下文轮数" width="100">
            <template #default="scope">
              <span v-if="scope.row.context_turns > 0" class="context-indicator">
                💭 {{ scope.row.context_turns }}轮
              </span>
              <span v-else>无</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120">
            <template #default="scope">
              <el-button
                size="small"
                @click="switchSession(scope.row.session_id)"
              >
                切换
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="createNewSession" type="primary">
            新建会话
          </el-button>
          <el-button @click="loadAllSessions" :loading="loadingSessions">
            刷新列表
          </el-button>
          <el-button @click="showSessions = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 设置弹窗 -->
    <el-dialog v-model="showSettings" title="设置" width="500px">
      <div class="dialog-content">
        <div class="settings-panel">
          <div class="setting-item">
            <span class="setting-label">字体大小</span>
            <el-slider v-model="settings.fontSize" :min="12" :max="20" @change="applySettings" />
          </div>
          <div class="setting-item">
            <span class="setting-label">主题模式</span>
            <el-radio-group v-model="settings.theme" @change="saveSettings">
              <el-radio label="light">浅色</el-radio>
              <el-radio label="dark">深色</el-radio>
            </el-radio-group>
          </div>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showSettings = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, nextTick, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'

// 响应式数据
const inputQuestion = ref('')
const loading = ref(false)
const loadingSessions = ref(false)
const messageList = reactive([])
const chatContentRef = ref(null)
const showHistory = ref(false)
const showSettings = ref(false)
const showSessions = ref(false)
const showQuickQuestions = ref(true)
const isQuickQuestionsExpanded = ref(true)

// 会话管理相关
const currentSessionId = ref('')
const conversationHistory = ref([])
const sessionsList = ref([])
const contextMemory = ref(0)

// 快捷问题
const quickQuestions = ref([
  '湿气重有什么表现？如何调理？',
  '肠胃不好可以喝小米粥吗？',
  '如何调理失眠？',
  '冬季养生有哪些注意事项？',
  '哪些穴位可以缓解头痛？',
  '中医如何看待感冒？',
  '如何判断自己是寒性还是热性体质？',
  '月经不调怎么用中医调理？',
  '经常上火是什么原因？',
  '中医减肥有什么好方法？',
  '哪些食物有补气血的作用？',
  '手脚冰凉怎么调理？',
  '中医怎么看待熬夜的危害？',
  '脾胃虚弱有哪些症状？',
  '肝火旺盛有什么表现？'
])

// 消息ID计数器
let messageCounter = 0

// 设置项
const settings = reactive({
  fontSize: 16,
  theme: 'light'
})

// 配置axios实例
const request = axios.create({
  baseURL: 'http://127.0.0.1:8000',
  timeout: 60000
})

// 生成唯一的消息ID
const generateMessageId = () => {
  messageCounter++
  return `msg_${Date.now()}_${messageCounter}`
}

// 格式化消息内容
const formatMessageContent = (content) => {
  return content.replace(/\n/g, '<br>').replace(/\n<br>/g, '<br><br>')
}

// 格式化消息时间
const formatMessageTime = (msg) => {
  if (!msg.timestamp) return ''
  const date = new Date(msg.timestamp)
  return `${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`
}

// 复制消息功能
const copyMessage = async (text) => {
  try {
    // 移除HTML标签，获取纯文本
    const plainText = text.replace(/<br>/g, '\n').replace(/<[^>]*>/g, '')
    
    // 使用现代剪贴板API
    await navigator.clipboard.writeText(plainText)
    ElMessage.success({
      message: '已复制到剪贴板',
      type: 'success',
      duration: 2000
    })
  } catch (err) {
    // 降级方案：使用老式方法
    const textArea = document.createElement('textarea')
    textArea.value = text.replace(/<br>/g, '\n').replace(/<[^>]*>/g, '')
    textArea.style.position = 'fixed'
    textArea.style.top = '0'
    textArea.style.left = '0'
    textArea.style.opacity = '0'
    document.body.appendChild(textArea)
    textArea.focus()
    textArea.select()
    
    try {
      const successful = document.execCommand('copy')
      if (successful) {
        ElMessage.success({
          message: '已复制到剪贴板',
          type: 'success',
          duration: 2000
        })
      } else {
        throw new Error('复制失败')
      }
    } catch (copyErr) {
      ElMessage.error('复制失败，请手动选择文本复制')
    } finally {
      document.body.removeChild(textArea)
    }
  }
}

// 滚动到指定消息
const scrollToMessage = (messageId) => {
  const element = document.getElementById(messageId)
  if (element) {
    showHistory.value = false
    setTimeout(() => {
      element.scrollIntoView({ 
        behavior: 'smooth',
        block: 'center'
      })
      element.classList.add('highlighted')
      setTimeout(() => element.classList.remove('highlighted'), 2000)
      ElMessage.success('已跳转到对应位置')
    }, 300)
  } else {
    ElMessage.warning('找不到对应的消息')
  }
}

// 切换主题
const toggleTheme = () => {
  settings.theme = settings.theme === 'light' ? 'dark' : 'light'
  saveSettings()
}

// 选择快捷问题
const selectQuickQuestion = (question) => {
  inputQuestion.value = question
  // 自动聚焦到输入框
  nextTick(() => {
    const textarea = document.querySelector('.modern-textarea textarea')
    if (textarea) {
      textarea.focus()
      // 将光标移动到末尾
      textarea.selectionStart = textarea.selectionEnd = textarea.value.length
    }
  })
}

// 切换快捷问题面板
const toggleQuickQuestions = () => {
isQuickQuestionsExpanded.value = !isQuickQuestionsExpanded.value
saveQuickQuestionsExpandedState()  // 保存展开状态
}

// 保存快捷问题面板状态
//const saveQuickQuestionsState = () => {
//  localStorage.setItem('showQuickQuestions', showQuickQuestions.value.toString())
//}

// 新增：保存展开状态的函数
const saveQuickQuestionsExpandedState = () => {
  localStorage.setItem('isQuickQuestionsExpanded', isQuickQuestionsExpanded.value.toString())
}

// 创建新会话
const createNewSession = async () => {
  try {
    const response = await request.get('/api/session/new')
    if (response.data.code === 200) {
      const newSessionId = response.data.data.session_id
      currentSessionId.value = newSessionId
      localStorage.setItem('current_session_id', newSessionId)
      
      messageList.length = 0
      conversationHistory.value = []
      contextMemory.value = 0
      
      messageList.push({
        type: 'assistant',
        content: `🎉 新会话已创建！会话ID: ${newSessionId}<br><br>我是您的中医养生朋友，有任何养生问题都可以问我。<br><br>💾 我们的对话会被准确记录<br>💭 我会记住最近3轮对话的上下文<br>🌿 让我们的交流更自然、更连贯`,
        timestamp: Date.now()
      })
      
      showSessions.value = false
    }
  } catch (error) {
    ElMessage.error('创建新会话失败: ' + (error.message || '网络错误'))
  }
}

// 加载所有会话
const loadAllSessions = async () => {
  loadingSessions.value = true
  try {
    const response = await request.get('/api/debug/sessions')
    if (response.data.code === 200) {
      sessionsList.value = response.data.data.sessions || []
    }
  } catch (error) {
    console.error('加载会话列表失败:', error)
    sessionsList.value = []
  } finally {
    loadingSessions.value = false
  }
}

// 切换会话
const switchSession = async (sessionId) => {
  try {
    const response = await request.get(`/api/session/${sessionId}/history?limit=20`)
    
    if (response.data.code === 200) {
      currentSessionId.value = sessionId
      localStorage.setItem('current_session_id', sessionId)
      messageList.length = 0
      
      const history = response.data.data.history || []
      const newHistory = []
      
      const sessionsResp = await request.get('/api/debug/sessions')
      if (sessionsResp.data.code === 200) {
        const sessionInfo = sessionsResp.data.data.sessions.find(s => s.session_id === sessionId)
        if (sessionInfo) {
          contextMemory.value = sessionInfo.context_count || 0
        }
      }
      
      history.forEach(record => {
        const userMsgId = generateMessageId()
        const assistantMsgId = generateMessageId()
        
        messageList.push({ 
          type: 'user', 
          content: record.question,
          id: userMsgId,
          timestamp: Date.now()
        })
        
        messageList.push({ 
          type: 'assistant', 
          content: `📅 【${record.time_str}】<br><br>${record.answer}`,
          id: assistantMsgId,
          timestamp: Date.now()
        })

        // 为历史记录添加messageId，用于跳转
        newHistory.push({
          ...record,  // 保持原有字段
          messageId: userMsgId  // 添加消息ID，与聊天记录中的用户消息ID对应
        })
      })
      conversationHistory.value = newHistory

      messageList.push({
        type: 'assistant',
        content: `✅ 已成功加载${history.length}条历史记录<br>💭 当前上下文记忆: ${contextMemory.value}条消息<br>🌿 可以继续我们的对话了`,
        timestamp: Date.now()
      })
      
      showSessions.value = false
    }
  } catch (error) {
    ElMessage.error('切换会话失败: ' + (error.message || '网络错误'))
  }
}

// 清空当前会话历史
const clearCurrentHistory = async () => {
  if (!currentSessionId.value) return
  
  try {
    await ElMessageBox.confirm(
      '确定要清空当前会话的所有历史记录和上下文记忆吗？此操作不可恢复。',
      '警告',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )
    
    const response = await request.delete(`/api/session/${currentSessionId.value}/history`)
    if (response.data.code === 200) {
      messageList.length = 0
      conversationHistory.value = []
      contextMemory.value = 0
      
      messageList.push({
        type: 'assistant',
        content: '📚 历史记录和上下文记忆已清空，新的对话即将开始！<br><br>💭 现在我可以专注地记住我们新的对话上下文了<br>🌿 有什么中医养生问题想问我吗？',
        timestamp: Date.now()
      })
      
      showHistory.value = false
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('清空历史失败:', error)
    }
  }
}

// 发送消息
const sendMessage = async () => {
  const question = inputQuestion.value.trim()
  if (!question || loading.value) return

  const userMessageId = generateMessageId()
  const userTimestamp = Date.now()
  
  messageList.push({ 
    type: 'user', 
    content: question,
    id: userMessageId,
    timestamp: userTimestamp
  })
  
  inputQuestion.value = ''
  loading.value = true

  try {
    const response = await request.post('/api/ask_zhongyi', {
      question: question,
      session_id: currentSessionId.value || undefined
    })

    if (response.data.code === 200) {
      const data = response.data.data
      const answer = data.answer
      
      if (data.session_id && data.session_id !== currentSessionId.value) {
        currentSessionId.value = data.session_id
        localStorage.setItem('current_session_id', data.session_id)
      }
      
      if (data.context_memory !== undefined) {
        contextMemory.value = data.context_memory
      }
      
      if (!data.is_history_query) {
        const assistantMessageId = generateMessageId()
        
        messageList.push({ 
          type: 'assistant', 
          content: answer,
          id: assistantMessageId,
          timestamp: Date.now()
        })
        
        conversationHistory.value.push({
          question: question,
          answer_short: answer.length > 100 ? answer.substring(0, 100) + '...' : answer,
          time_str: new Date(userTimestamp).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'}),
          answer: answer,  // 保存完整答案
          messageId: userMessageId
        })
      } else {
        const assistantMessageId = generateMessageId()
        messageList.push({ 
          type: 'assistant', 
          content: answer,
          id: assistantMessageId,
          timestamp: Date.now()
        })
      }
    } else {
      const errorMessageId = generateMessageId()
      messageList.push({ 
        type: 'assistant', 
        content: '抱歉，暂时无法回答您的问题。',
        id: errorMessageId,
        timestamp: Date.now()
      })
    }
  } catch (error) {
    const errorMessageId = generateMessageId()
    messageList.push({ 
      type: 'assistant', 
      content: '抱歉，接口调用失败，请稍后再试。',
      id: errorMessageId,
      timestamp: Date.now()
    })
  } finally {
    loading.value = false
    nextTick(() => {
      if (chatContentRef.value) {
        chatContentRef.value.scrollTop = chatContentRef.value.scrollHeight
      }
    })
  }
}

// 处理回车发送
const handleEnter = (event) => {
  if (event.shiftKey) {
    inputQuestion.value += '\n'
  } else {
    sendMessage()
  }
}

// 新建对话
const newChat = () => {
  createNewSession()
}

// 加载当前会话的历史记录
const loadCurrentSessionHistory = async () => {
  if (!currentSessionId.value) return
  
  try {
    const response = await request.get(`/api/session/${currentSessionId.value}/history?limit=50`)
    if (response.data.code === 200) {
      const history = response.data.data.history || []
      
      // 修改：重新为历史记录生成messageId，与当前消息列表匹配
      const newHistory = []
      
      // 遍历当前消息列表，找到用户消息和历史记录的对应关系
      const userMessages = messageList.filter(msg => msg.type === 'user')
      
      // 为每条历史记录分配messageId
      history.forEach((record, index) => {
        const userMsg = userMessages[index]
        const messageId = userMsg ? userMsg.id : generateMessageId()
        
        newHistory.push({
          ...record,
          answer_short: record.answer ? 
            (record.answer.length > 100 ? record.answer.substring(0, 100) + '...' : record.answer) :
            record.answer_short,
          messageId: messageId
        })
      })
      
      conversationHistory.value = newHistory
    }
  } catch (error) {
    console.error('加载历史记录失败:', error)
  }
}

// 应用设置
const applySettings = () => {
  const allMessageTexts = document.querySelectorAll('.message-text')
  allMessageTexts.forEach(el => {
    el.style.fontSize = settings.fontSize + 'px'
  })
}

// 保存设置
const saveSettings = () => {
  localStorage.setItem('chatSettings', JSON.stringify(settings))
  applySettings()
  if (showSettings.value) {
    ElMessage.success('设置已保存并生效')
  }
}

// 页面加载时初始化
onMounted(async () => {
  const savedSettings = localStorage.getItem('chatSettings')
  if (savedSettings) {
    try {
      const parsedSettings = JSON.parse(savedSettings)
      settings.fontSize = parsedSettings.fontSize || 16
      settings.theme = parsedSettings.theme || 'light'
    } catch (e) {
      settings.fontSize = 16
      settings.theme = 'light'
    }
  }
  
  // 加载快捷问题面板状态
  const savedQuickQuestionsState = localStorage.getItem('showQuickQuestions')
  if (savedQuickQuestionsState !== null) {
    showQuickQuestions.value = savedQuickQuestionsState === 'true'
  }
  
  // 新增：加载展开状态
  const savedExpandedState = localStorage.getItem('isQuickQuestionsExpanded')
  if (savedExpandedState !== null) {
    isQuickQuestionsExpanded.value = savedExpandedState === 'true'
  }
  
  nextTick(() => {
    applySettings()
  })

  const savedSessionId = localStorage.getItem('current_session_id')
  if (savedSessionId) {
    currentSessionId.value = savedSessionId
    await loadCurrentSessionHistory()
  } else {
    await createNewSession()
  }

  await loadAllSessions()
})
</script>

<style>
/* 全局样式：重置根元素和页面的默认边距 */
html, body {
  margin: 0;
  padding: 0;
  width: 100%;
  height: 100%;
  overflow: hidden; /* 防止页面层级出现滚动条 */
}
</style>

<style scoped>
/* 全局容器 */
.modern-chat-container {
  width: 100vw;/* 修改：使用视口宽度(vw)，而非100% */
  height: 100vh;/* 使用视口高度 */
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'PingFang SC', sans-serif;
  transition: background-color 0.3s ease;
  overflow: hidden;/* 防止内部元素溢出导致出现外部滚动条 */
  /*  确保容器自身无外边距和内边距 */
  margin: 0;
  padding: 0;
}

.modern-chat-container.dark {
  background: #1a1a2e;
  color: #e4e6eb;
}

/* 顶部导航栏 */
.modern-header {
  background: linear-gradient(135deg, #2c3e50 0%, #4a6491 100%);
  color: white;
  padding: 0 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.dark .modern-header {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
}

.header-content {
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 0;
}

.logo-section {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.logo {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 20px;
  font-weight: 600;
}

.logo-icon {
  font-size: 24px;
}

.header-subtitle {
  font-size: 12px;
  opacity: 0.9;
  font-weight: 300;
  letter-spacing: 1px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 20px;
}

.session-info {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 12px;
  background: rgba(255, 255, 255, 0.1);
  padding: 6px 12px;
  border-radius: 20px;
  backdrop-filter: blur(10px);
}

.context-badge {
  font-size: 11px;
  background: rgba(255, 215, 0, 0.2);
  color: #ffd700;
  padding: 2px 8px;
  border-radius: 20px;
  border: 1px solid rgba(255, 215, 0, 0.3);
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 0.8; }
  50% { opacity: 1; }
}

.theme-toggle {
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 50%;
  cursor: pointer;
  transition: all 0.3s ease;
  border: 1px solid rgba(255, 255, 255, 0.2);
  font-size: 16px;
}

.theme-toggle:hover {
  background: rgba(255, 255, 255, 0.2);
  transform: rotate(15deg);
}

/* 聊天主体区域 */
.modern-chat-main {
  flex: 1;/* 占据剩余空间 */
  display: flex;/* 自身也是Flex容器，用于水平排列Sidebar和Content */
  max-width: 1200px;
  width: 100%;
  margin: 20px auto 0;
  background: white;
  border-radius: 12px 12px 0 0;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
  overflow: hidden;/* 防止内部内容溢出 */
  min-height: 0; /*关键！允许内部flex子项收缩 */
  /*确保聊天区域至少有50%的视口高度 min-height: 50vh;*/
  
}

.dark .modern-chat-main {
  background: #16213e;
  color: #e4e6eb;
}

/* 左侧侧边栏 */
.modern-sidebar {
  width: 240px;
  background: #f8f9fa;
  border-right: 1px solid #e9ecef;
  display: flex;
  flex-direction: column;
  transition: all 0.3s ease;
}

.dark .modern-sidebar {
  background: #0f3460;
  border-right-color: #1a1a2e;
}

.sidebar-header {
  padding: 20px 20px 16px;
  border-bottom: 1px solid #e9ecef;
}

.dark .sidebar-header {
  border-bottom-color: #1a1a2e;
}

.sidebar-header h3 {
  font-size: 16px;
  font-weight: 600;
  color: #495057;
  margin: 0;
}

.dark .sidebar-header h3 {
  color: #adb5bd;
}

.sidebar-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 20px;
  color: #6c757d;
  cursor: pointer;
  transition: all 0.2s ease;
  border-left: 4px solid transparent;
}

.dark .sidebar-item {
  color: #adb5bd;
}

.sidebar-item:hover {
  background: #e9ecef;
  color: #495057;
  border-left-color: #4a6491;
}

.dark .sidebar-item:hover {
  background: #1a1a2e;
  color: #e4e6eb;
  border-left-color: #4a6491;
}

.sidebar-item.active {
  background: #e3f2fd;
  color: #1565c0;
  border-left-color: #1565c0;
  font-weight: 500;
}

.dark .sidebar-item.active {
  background: #1a1a2e;
  color: #64b5f6;
  border-left-color: #64b5f6;
}

.icon {
  font-size: 18px;
  width: 20px;
  text-align: center;
}

/* 聊天内容区 */
.modern-chat-content {
  flex: 1;
  padding: 24px 32px;
  overflow-y: auto;/* 内容多时滚动 */
  display: flex;
  flex-direction: column;
  gap: 20px;
  background: white;
  min-height: 0; /* 关键！确保自身可被压缩，滚动生效 */
}

.dark .modern-chat-content {
  background: #16213e;
}

/* 消息容器 */
.message-wrapper {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  max-width: 80%;
  animation: messageSlideIn 0.3s ease-out;
}

@keyframes messageSlideIn {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.message-wrapper.highlighted {
  animation: highlightPulse 2s ease;
  background: rgba(30, 136, 229, 0.1);
  border-radius: 12px;
  padding: 8px;
  margin: -8px;
}

@keyframes highlightPulse {
  0% { background: rgba(30, 136, 229, 0.2); }
  70% { background: rgba(30, 136, 229, 0.1); }
  100% { background: rgba(30, 136, 229, 0.1); }
}

/* 用户消息：右侧 */
.message-wrapper.user {
  align-self: flex-end;
  flex-direction: row-reverse;
}

/* 助手消息：左侧 */
.message-wrapper.assistant {
  align-self: flex-start;
}

/* 消息头像 */
.message-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 600;
  color: white;
  flex-shrink: 0;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.user-avatar {
  background: linear-gradient(135deg, #4caf50 0%, #2e7d32 100%);
}

.assistant-avatar {
  background: linear-gradient(135deg, #2196f3 0%, #1565c0 100%);
}

/* 消息气泡 */
.message-bubble {
  padding: 16px 20px;
  border-radius: 20px;
  font-size: 15px;
  line-height: 1.6;
  word-wrap: break-word;
  max-width: 100%;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  position: relative;
}

.user-bubble {
  background: linear-gradient(135deg, #2196f3 0%, #1976d2 100%);
  color: white;
  border-bottom-right-radius: 8px;
}

.assistant-bubble {
  background: #f8f9fa;
  color: #212529;
  border-bottom-left-radius: 8px;
  border: 1px solid #e9ecef;
}

.dark .assistant-bubble {
  background: #0f3460;
  color: #e4e6eb;
  border-color: #1a1a2e;
}

.message-text h3 {
  font-size: 18px;
  font-weight: 600;
  margin: 0 0 12px 0;
  color: #1565c0;
}

.dark .message-text h3 {
  color: #64b5f6;
}

.message-text p {
  margin: 0 0 12px 0;
  color: #495057;
}

.dark .message-text p {
  color: #adb5bd;
}

.feature-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 16px 0;
  padding: 16px;
  background: #f8f9fa;
  border-radius: 12px;
  border: 1px solid #e9ecef;
}

.dark .feature-list {
  background: #1a1a2e;
  border-color: #0f3460;
}

.feature-item {
  font-size: 14px;
  color: #495057;
}

.dark .feature-item {
  color: #adb5bd;
}

/* 消息操作按钮 */
.message-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 8px;
  opacity: 0;
  transition: opacity 0.2s ease;
}

.message-bubble:hover .message-actions {
  opacity: 1;
}

.action-btn {
  background: transparent;
  border: none;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 14px;
  color: #666;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  gap: 4px;
}

.dark .action-btn {
  color: #aaa;
}

.action-btn:hover {
  background: rgba(0, 0, 0, 0.05);
  color: #2196f3;
}

.dark .action-btn:hover {
  background: rgba(255, 255, 255, 0.1);
  color: #64b5f6;
}

.copy-btn {
  font-size: 16px;
}

.message-time {
  font-size: 12px;
  color: #6c757d;
  margin-top: 8px;
  opacity: 0.8;
  text-align: right;
}

.assistant-bubble .message-time {
  text-align: left;
}

/* 优化加载动画 */
.typing {
  padding: 20px 24px;
  min-width: 120px;
}

.typing-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.typing-text {
  font-size: 14px;
  color: #666;
  font-weight: 500;
  animation: typingPulse 1.5s infinite ease-in-out;
}

.dark .typing-text {
  color: #aaa;
}

@keyframes typingPulse {
  0%, 100% { opacity: 0.6; }
  50% { opacity: 1; }
}

.typing-dots {
  display: flex;
  gap: 6px;
}

.typing-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #666;
  animation: typingBounce 1.4s infinite ease-in-out both;
}

.dark .typing-dot {
  background: #aaa;
}

.typing-dot:nth-child(1) { animation-delay: -0.32s; }
.typing-dot:nth-child(2) { animation-delay: -0.16s; }
.typing-dot:nth-child(3) { animation-delay: 0s; }

@keyframes typingBounce {
  0%, 80%, 100% { 
    transform: scale(0);
    opacity: 0.5;
  }
  40% { 
    transform: scale(1);
    opacity: 1;
  }
}

/* 底部输入区 */
.modern-input-area {
  background: white;
  border-top: 1px solid #e9ecef;
  padding: 10px 32px 15px; /*  上内边距从20px减为15px */
  box-shadow: 0 -2px 8px rgba(0, 0, 0, 0.05);
  /* 确保它是一个正常的块级元素，flex-grow为0，不参与上方空间分配 */
  flex-shrink: 0;
  /* max-height: 40vh; 限制整个输入区域的最大高度为视口的40% */
  /* overflow-y: auto; 当内容超出最大高度时，在区域内滚动 */
  /* 改为设置一个最小高度，并允许根据内容增长 */
  min-height: fit-content;
}

.dark .modern-input-area {
  background: #16213e;
  border-top-color: #1a1a2e;
}

/* 快捷问题面板 */
.quick-questions-panel {
  background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);
  border-radius: 12px;
  padding: 12px 20px;/* 修改：同时减少上下内边距 */
  margin-bottom: 12px; /* 修改：减少与下方输入框的距离 */
  border: 1px solid #e0e0e0;
  max-width: 900px;
  margin-left: auto;
  margin-right: auto;
}

.dark .quick-questions-panel {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  border-color: #1a1a2e;
}

.quick-questions-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.quick-title {
  font-size: 14px;
  font-weight: 600;
  color: #495057;
}

.dark .quick-title {
  color: #adb5bd;
}

.quick-toggle {
  background: rgba(33, 150, 243, 0.1);
  color: #2196f3;
  border: 1px solid rgba(33, 150, 243, 0.2);
  border-radius: 6px;
  padding: 4px 12px;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.quick-toggle:hover {
  background: rgba(33, 150, 243, 0.2);
  border-color: rgba(33, 150, 243, 0.3);
}

.quick-questions-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 8px;
  max-height: 120px;
  overflow-y: auto;
  padding-right: 4px;
}

.quick-questions-grid::-webkit-scrollbar {
  width: 4px;
}

.quick-questions-grid::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.05);
  border-radius: 2px;
}

.quick-questions-grid::-webkit-scrollbar-thumb {
  background: rgba(0, 0, 0, 0.2);
  border-radius: 2px;
}

.dark .quick-questions-grid::-webkit-scrollbar-track {
  background: rgba(255, 255, 255, 0.05);
}

.dark .quick-questions-grid::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.2);
}

.quick-question-btn {
  background: white;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 13px;
  color: #495057;
  text-align: left;
  cursor: pointer;
  transition: all 0.2s ease;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dark .quick-question-btn {
  background: #0f3460;
  border-color: #1a1a2e;
  color: #adb5bd;
}

.quick-question-btn:hover {
  background: #e3f2fd;
  border-color: #2196f3;
  color: #1565c0;
  transform: translateY(-1px);
  box-shadow: 0 2px 8px rgba(33, 150, 243, 0.2);
}

.dark .quick-question-btn:hover {
  background: #1a1a2e;
  border-color: #2196f3;
  color: #64b5f6;
  box-shadow: 0 2px 8px rgba(33, 150, 243, 0.3);
}

.input-container {
  max-width: 900px;
  margin: 0 auto;
  display: flex;
  gap: 12px;
  align-items: flex-end;
  margin-top: 8px; /* 可以添加或调整此值，例如从默认的0调整为12px，或从更大的值调小 */
}

:deep(.modern-textarea) {
  flex: 1;
  border: 1px solid #e0e0e0;
  border-radius: 12px;
  padding: 12px 20px;
  font-size: 15px;
  transition: all 0.3s ease;
  background: white;
  color: #212529;
  min-height: 52px;
  resize: none;
  line-height: 1.5;
  font-family: inherit;
}

:deep(.modern-textarea:hover) {
  border-color: #2196f3;
}

:deep(.modern-textarea:focus-within) {
  border-color: #1976d2;
  box-shadow: 0 0 0 3px rgba(25, 118, 210, 0.1);
  outline: none;
}

:deep(.modern-textarea::placeholder) {
  color: #757575;
}

.dark :deep(.modern-textarea) {
  background: #0f3460;
  color: #e4e6eb;
  border-color: #1a1a2e;
}

:deep(.send-btn) {
  padding: 12px 28px;
  border-radius: 12px;
  background: linear-gradient(135deg, #2196f3 0%, #1976d2 100%);
  border: none;
  font-weight: 600;
  font-size: 15px;
  color: white;
  cursor: pointer;
  transition: all 0.3s ease;
  box-shadow: 0 4px 12px rgba(33, 150, 243, 0.3);
  display: flex;
  align-items: center;
  gap: 8px;
  height: 52px;
  min-width: 100px;
}

:deep(.send-btn:hover:not(:disabled)) {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(33, 150, 243, 0.4);
}

:deep(.send-btn:disabled) {
  opacity: 0.6;
  cursor: not-allowed;
  transform: none !important;
  box-shadow: none !important;
}

.input-tip {
  text-align: center;
  margin-top: 8px;
  font-size: 12px;
  color: #757575;
  opacity: 0.8;
}

.dark .input-tip {
  color: #adb5bd;
}

/* 弹窗样式 */
:deep(.el-dialog) {
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid #e0e0e0;
}

.dark :deep(.el-dialog) {
  background: #16213e;
  border-color: #1a1a2e;
  color: #e4e6eb;
}

:deep(.el-dialog__header) {
  border-bottom: 1px solid #e0e0e0;
  padding: 20px 24px;
  margin: 0;
}

.dark :deep(.el-dialog__header) {
  border-bottom-color: #1a1a2e;
}

:deep(.el-dialog__title) {
  font-weight: 600;
  font-size: 18px;
  color: #212529;
}

.dark :deep(.el-dialog__title) {
  color: #e4e6eb;
}

:deep(.el-dialog__body) {
  padding: 0;
}

.dialog-content {
  padding: 24px;
  max-height: 60vh;
  overflow-y: auto;
}

.dialog-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  width: 100%;
  padding: 20px 24px;
  border-top: 1px solid #e0e0e0;
}

.dark .dialog-footer {
  border-top-color: #1a1a2e;
}

:deep(.el-dialog__footer) {
  padding: 0;
  margin: 0;
}

/* 历史记录弹窗 */
.history-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.empty-history {
  text-align: center;
  padding: 40px 20px;
  color: #757575;
  font-style: italic;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

.empty-icon {
  font-size: 40px;
  opacity: 0.5;
}

.history-record {
  padding: 16px;
  border: 1px solid #e0e0e0;
  border-radius: 12px;
  background: #f8f9fa;
  transition: all 0.3s ease;
  cursor: default;
}

.dark .history-record {
  background: #0f3460;
  border-color: #1a1a2e;
  color: #e4e6eb;
}

.history-record.clickable {
  cursor: pointer;
}

.history-record.clickable:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  border-color: #2196f3;
  background: #e3f2fd;
}

.dark .history-record.clickable:hover {
  background: #1a1a2e;
  border-color: #2196f3;
}

.history-question {
  font-weight: 500;
  margin-bottom: 8px;
  color: #212529;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.dark .history-question {
  color: #e4e6eb;
}

.jump-link {
  font-size: 11px;
  color: #2196f3;
  background: rgba(33, 150, 243, 0.1);
  padding: 4px 8px;
  border-radius: 20px;
  font-weight: 600;
  transition: all 0.3s ease;
  border: 1px solid rgba(33, 150, 243, 0.2);
  flex-shrink: 0;
}

.history-record.clickable:hover .jump-link {
  background: rgba(33, 150, 243, 0.2);
  border-color: rgba(33, 150, 243, 0.3);
  transform: translateX(2px);
}

.history-answer {
  color: #495057;
  font-size: 13px;
  line-height: 1.4;
  margin-bottom: 8px;
}

.dark .history-answer {
  color: #adb5bd;
}

.history-time {
  font-size: 11px;
  color: #757575;
  text-align: right;
}

.dark .history-time {
  color: #8d99ae;
}

/* 会话管理弹窗 */
:deep(.sessions-table) {
  border: none;
}

:deep(.sessions-table .el-table) {
  background: transparent;
  border: none;
}

:deep(.sessions-table .el-table th) {
  background: #f8f9fa !important;
  color: #495057 !important;
  font-weight: 600;
  font-size: 13px;
  border-bottom: 1px solid #e0e0e0;
  padding: 12px 0;
}

.dark :deep(.sessions-table .el-table th) {
  background: #0f3460 !important;
  color: #adb5bd !important;
  border-bottom-color: #1a1a2e;
}

:deep(.sessions-table .el-table tr) {
  background: transparent;
  transition: background-color 0.3s ease;
}

:deep(.sessions-table .el-table tr:hover) {
  background: #f8f9fa !important;
}

.dark :deep(.sessions-table .el-table tr:hover) {
  background: #1a1a2e !important;
}

:deep(.sessions-table .el-table td) {
  background: transparent;
  color: #495057;
  border-bottom: 1px solid #e0e0e0;
  padding: 16px 0;
  font-size: 13px;
}

.dark :deep(.sessions-table .el-table td) {
  color: #adb5bd;
  border-bottom-color: #1a1a2e;
}

.context-indicator {
  background: rgba(255, 193, 7, 0.1);
  color: #ff9800;
  padding: 4px 8px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: 1px solid rgba(255, 193, 7, 0.2);
}

/* 设置面板 */
.settings-panel {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.setting-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding-bottom: 16px;
  border-bottom: 1px solid #e0e0e0;
}

.setting-item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.setting-label {
  font-size: 14px;
  font-weight: 500;
  color: #495057;
  min-width: 80px;
}

.dark .setting-label {
  color: #adb5bd;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .modern-chat-main {
    flex-direction: column;
    margin: 0;
    border-radius: 0;
  }
  
  .modern-sidebar {
    width: 100%;
    flex-direction: row;
    overflow-x: auto;
    padding: 0;
    border-right: none;
    border-bottom: 1px solid #e9ecef;
  }
  
  .sidebar-header {
    display: none;
  }
  
  .sidebar-item {
    flex-direction: column;
    padding: 12px 16px;
    min-width: 80px;
    border-left: none;
    border-bottom: 3px solid transparent;
  }
  
  .sidebar-item.active {
    border-left: none;
    border-bottom-color: #1565c0;
  }
  
  .modern-chat-content {
    padding: 16px 20px;
  }
  
  .message-wrapper {
    max-width: 90%;
  }
  
  .modern-input-area {
    padding: 16px 20px;
  }
  
  .quick-questions-panel {
    margin: 0 16px 12px 16px;
  }
  
  .quick-questions-grid {
    grid-template-columns: 1fr;
    max-height: 100px;
  }
  
  .quick-question-btn {
    white-space: normal;
    line-height: 1.4;
  }
  
  .input-container {
    flex-direction: column;
  }
  
  .header-content {
    flex-direction: column;
    align-items: flex-start;
    gap: 12px;
  }
  
  .header-actions {
    width: 100%;
    justify-content: space-between;
  }
  
  :deep(.el-dialog) {
    width: 95% !important;
  }
}
</style>