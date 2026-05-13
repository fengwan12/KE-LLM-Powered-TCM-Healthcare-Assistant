<template>
	<view class="modern-chat-container" :class="settings.theme">
		<!-- 顶部导航栏 -->
		<view class="wx-header" :style="{ paddingTop: statusBarHeight + 'px' }">
			<view class="wx-nav-bar">
				<!-- 左侧功能按钮 -->
				<view class="wx-nav-left">
					<view class="wx-button-group">
						<view class="wx-icon-btn" @click="openHistoryPopup">
							<text class="wx-icon">📚</text>
							<text class="wx-btn-text" v-if="showButtonText">历史</text>
						</view>
						<view class="wx-icon-btn" @click="openSessionsPopup">
							<text class="wx-icon">🗂️</text>
							<text class="wx-btn-text" v-if="showButtonText">会话</text>
						</view>
						<view class="wx-icon-btn" @click="openSettingsPopup">
							<text class="wx-icon">⚙️</text>
							<text class="wx-btn-text" v-if="showButtonText">设置</text>
						</view>
					</view>
				</view>
				
				<!-- 中间Logo -->
				<view class="wx-nav-center">
					<view class="wx-logo">
						<text class="wx-logo-icon">🌿</text>
						<text class="wx-logo-text">中医药助手</text>
					</view>
				</view>
				
				<!-- 右侧主题切换 -->
				<view class="wx-nav-right">
					<view class="wx-icon-btn" @click="toggleTheme">
						<text class="wx-icon" v-if="settings.theme === 'light'">🌙</text>
						<text class="wx-icon" v-else>☀️</text>
					</view>
				</view>
			</view>
		</view>

		<!-- 聊天内容区 -->
		<scroll-view
			class="modern-chat-content"
			scroll-y
			:scroll-into-view="scrollToId"
			:scroll-top="scrollTop"
			scroll-with-animation
			:style="{ height: scrollHeight + 'px' }"
		>
			<!-- 欢迎消息 -->
			<view class="message-wrapper assistant" id="welcome-message">
				<view class="message-avatar assistant-avatar">医</view>
				<view class="message-bubble assistant-bubble">
					<view class="message-text">
						<view class="welcome-title">您好！我是中医药健康助手</view>
						<text class="welcome-desc">我可以为您解答养生、食疗、穴位按摩等中医健康问题。</text>
						<view class="feature-list">
							<view class="feature-item">💾 完整的对话历史记录</view>
							<view class="feature-item">💭 智能上下文记忆（最多3轮对话）</view>
							<view class="feature-item">🔍 点击历史记录可跳转到对应位置</view>
							<view class="feature-item">📋 支持复制助手回答</view>
						</view>
						<view style="margin-top: 20rpx;">
							<text style="font-weight: bold;">当前会话ID:</text> {{ currentSessionId }}
							<text v-if="contextMemory > 0" class="context-badge">💭 记住{{ contextMemory }}条对话</text>
						</view>
					</view>
				</view>
			</view>

			<!-- 聊天记录列表 -->
			<view
				v-for="(msg, index) in messageList"
				:key="msg.id || index"
				:id="msg.id"
				:class="['message-wrapper', msg.role === 'user' ? 'user' : 'assistant']"
			>
				<template v-if="msg.role === 'user'">
					<view class="message-bubble user-bubble">
						<view class="message-text">{{ msg.content }}</view>
						<view class="message-time">{{ formatMessageTime(msg) }}</view>
					</view>
					<view class="message-avatar user-avatar">您</view>
				</template>
				<template v-else>
					<view class="message-avatar assistant-avatar">医</view>
					<view class="message-bubble assistant-bubble">
						<view class="message-text" :style="{ fontSize: settings.fontSize + 'px' }">
							{{ msg.content }}
						</view>
						<view class="message-actions">
							<button class="action-btn copy-btn" @click="copyMessage(msg.content)" plain size="mini">
								📋 复制
							</button>
						</view>
						<view class="message-time">{{ formatMessageTime(msg) }}</view>
					</view>
				</template>
			</view>

			<!-- 加载中状态 -->
			<view v-if="loading" class="message-wrapper assistant">
				<view class="message-avatar assistant-avatar">医</view>
				<view class="message-bubble assistant-bubble typing">
					<view class="typing-container">
						<text class="typing-text">正在思考中</text>
						<view class="typing-dots">
							<view class="typing-dot"></view>
							<view class="typing-dot"></view>
							<view class="typing-dot"></view>
						</view>
					</view>
				</view>
			</view>
		</scroll-view>

		<!-- 底部输入区 -->
		<view class="modern-input-area">
			<!-- 添加快捷问题面板 -->
			<view class="quick-questions-panel">
				<view class="quick-questions-header" @click="toggleQuickQuestions">
					<text class="quick-title">试试问这些：</text>
					<button class="quick-toggle" plain size="mini">
						{{ isQuickQuestionsExpanded ? '收起' : '展开' }}
					</button>
				</view>
				<view v-if="isQuickQuestionsExpanded" class="quick-questions-grid">
					<button
						v-for="(question, index) in quickQuestions"
						:key="index"
						class="quick-question-btn"
						@click="selectQuickQuestion(question)"
						plain
						size="mini"
					>
						{{ question }}
					</button>
				</view>
			</view>

			<view class="input-container">
				<textarea
					v-model="inputQuestion"
					placeholder="请输入您的问题，按发送键发送..."
					@confirm="sendMessage"
					:maxlength="500"
					:auto-height="true"
					confirm-type="send"
					class="modern-textarea"
					:cursor-spacing="20"
				/>
				<button
					type="primary"
					@click="sendMessage"
					:disabled="loading || !inputQuestion.trim()"
					class="send-btn"
				>
					<text>发送</text>
				</button>
			</view>
			<view class="input-tip">
				<text>温馨提示：本助手提供养生调理建议，不替代专业医疗诊断。如有急症请及时就医。</text>
			</view>
		</view>

		<!-- 历史记录弹窗 -->
		<view v-if="showHistory" class="popup-overlay" @click="closeHistoryPopup">
			<view class="popup-content" @click.stop>
				<view class="popup-header">
					<text class="popup-title">历史记录</text>
					<button class="popup-close" @click="closeHistoryPopup" plain>✕</button>
				</view>
				<scroll-view class="popup-body" scroll-y>
					<view v-if="conversationHistory.length === 0" class="empty-history">
						<view class="empty-icon">📚</view>
						<view class="empty-text">当前会话暂无历史记录</view>
					</view>
					<view
						v-for="(record, idx) in conversationHistory"
						:key="idx"
						class="history-record"
						:class="{ 'clickable': record.messageId }"
						@click="record.messageId ? scrollToMessage(record.messageId) : null"
					>
						<view class="history-question">
							<text style="font-weight: bold;">您问：</text>{{ record.question }}
							<text v-if="record.messageId" class="jump-link">点击跳转 ↗</text>
						</view>
						<view class="history-answer">
							<text style="font-weight: bold;">回答：</text>{{ record.answer_short }}
						</view>
						<view class="history-time">{{ record.time_str }}</view>
					</view>
				</scroll-view>
				<view class="popup-footer">
					<button @click="clearCurrentHistory" type="warn" class="footer-btn" :loading="clearingHistory">清空历史</button>
					<button @click="closeHistoryPopup" class="footer-btn">关闭</button>
				</view>
			</view>
		</view>

		<!-- 会话管理弹窗 -->
		<view v-if="showSessions" class="popup-overlay" @click="closeSessionsPopup">
			<view class="popup-content" @click.stop>
				<view class="popup-header">
					<text class="popup-title">会话管理</text>
					<button class="popup-close" @click="closeSessionsPopup" plain>✕</button>
				</view>
				<scroll-view class="popup-body" scroll-y>
					<view v-if="loadingSessions" class="loading-sessions">
						<view class="loading-icon">⏳</view>
						<view class="loading-text">正在加载会话列表...</view>
					</view>
					<view v-else-if="sessionsList.length === 0" class="empty-history">
						<view class="empty-icon">🗂️</view>
						<view class="empty-text">暂无其他会话</view>
					</view>
					<view
						v-else
						v-for="(session, idx) in sessionsList"
						:key="idx"
						class="session-record"
					>
						<view class="session-id">
							<text style="font-weight: bold;">会话ID:</text> 
							<text class="session-code">{{ session.session_id }}</text>
						</view>
						<view class="session-time">
							<text style="font-weight: bold;">创建时间:</text> {{ session.created_at }}
						</view>
						<view class="session-meta">
							<view class="session-meta-item" v-if="session.history_count > 0">
								<text>历史数:</text> {{ session.history_count }}
							</view>
							<view class="session-meta-item" v-if="session.context_turns > 0">
								<text>💭 记住{{ session.context_turns }}轮对话</text>
							</view>
						</view>
						<view class="session-actions">
							<button 
								class="session-action-btn" 
								@click.stop="switchSession(session.session_id)" 
								plain 
								size="mini"
								:disabled="session.session_id === currentSessionId"
							>
								{{ session.session_id === currentSessionId ? '当前会话' : '切换' }}
							</button>
						</view>
					</view>
				</scroll-view>
				<view class="popup-footer">
					<button @click="createNewSession" type="primary" class="footer-btn" :loading="creatingSession">新建会话</button>
					<button @click="loadAllSessions" class="footer-btn" :loading="loadingSessions">刷新列表</button>
					<button @click="closeSessionsPopup" class="footer-btn">关闭</button>
				</view>
			</view>
		</view>

		<!-- 设置弹窗 -->
		<view v-if="showSettings" class="popup-overlay" @click="closeSettingsPopup">
			<view class="popup-content" @click.stop>
				<view class="popup-header">
					<text class="popup-title">设置</text>
					<button class="popup-close" @click="closeSettingsPopup" plain>✕</button>
				</view>
				<view class="popup-body">
					<view class="settings-panel">
						<!-- 新增：服务器配置 -->
						<view class="setting-item">
							<view class="setting-label">服务器配置</view>
							<view class="setting-control">
								<input
									v-model="backendConfig"
									placeholder="例如：http://192.168.1.200:8000"
									class="backend-input"
									@confirm="saveBackendConfig"
								/>
							</view>
							<view class="setting-actions">
								<button @click="testBackendConfig" size="mini" type="primary" :loading="testingConnection">测试连接</button>
								<button @click="saveBackendConfig" size="mini" plain>保存</button>
								<button @click="autoDiscoverBackend" size="mini" plain>自动发现</button>
							</view>
							<view class="current-config">
								当前配置: {{ baseURL || '未配置' }}
							</view>
							<view class="config-tip">
								请确保手机和电脑在同一WiFi网络
							</view>
						</view>
						
						<view class="setting-item">
							<view class="setting-label">字体大小</view>
							<view class="setting-control">
								<slider 
									:value="settings.fontSize" 
									min="12" 
									max="20" 
									@change="onFontSizeChange"
									show-value
									style="width: 100%;"
								/>
							</view>
						</view>
						<view class="setting-item">
							<view class="setting-label">主题模式</view>
							<radio-group @change="onThemeChange" class="theme-radio-group">
								<label class="radio-item">
									<radio value="light" :checked="settings.theme === 'light'" color="#2196f3" />
									<text>浅色模式</text>
								</label>
								<label class="radio-item">
									<radio value="dark" :checked="settings.theme === 'dark'" color="#2196f3" />
									<text>深色模式</text>
								</label>
							</radio-group>
						</view>
					</view>
				</view>
				<view class="popup-footer">
					<button @click="closeSettingsPopup" class="footer-btn">关闭</button>
				</view>
			</view>
		</view>
	</view>
</template>

<script>
export default {
	data() {
		return {
			// 基础配置
			statusBarHeight: 0,
			showButtonText: true,
			// API配置 - 动态配置
			baseURL: '',
			backendConfig: '',
			testingConnection: false,
			// 输入相关
			inputQuestion: '',
			// 状态相关
			loading: false,
			isQuickQuestionsExpanded: true,
			loadingSessions: false,
			creatingSession: false,
			clearingHistory: false,
			// 弹窗状态
			showHistory: false,
			showSettings: false,
			showSessions: false,
			// 消息相关
			messageList: [],
			conversationHistory: [],
			// 会话相关
			currentSessionId: '',
			sessionsList: [],
			contextMemory: 0,
			// 滚动相关
			scrollToId: '',
			scrollTop: 0,
			scrollHeight: 500,
			// 设置
			settings: {
				fontSize: 16,
				theme: 'light'
			},
			// 快捷问题
			quickQuestions: [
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
			]
		};
	},

	onLoad() {
		// 获取状态栏高度
		const systemInfo = uni.getSystemInfoSync();
		this.statusBarHeight = systemInfo.statusBarHeight || 0;
		
		// 检测屏幕宽度
		const windowWidth = systemInfo.windowWidth;
		this.showButtonText = windowWidth > 400;
		
		this.calculateScrollHeight();
		
		// 加载本地数据
		this.loadLocalData();
		
		// 检查后端配置
		this.checkBackendConfig();
	},

	methods: {
		// 计算滚动区域高度
		calculateScrollHeight() {
			uni.getSystemInfo({
				success: (res) => {
					const windowHeight = res.windowHeight;
					const topAreaHeight = 50 + (this.statusBarHeight || 0);
					const bottomAreaHeight = 175;
					this.scrollHeight = windowHeight - topAreaHeight - bottomAreaHeight;
					this.scrollHeight = Math.max(this.scrollHeight, 300);
				}
			});
		},

		// 加载本地数据
		loadLocalData() {
			try {
				const saved = uni.getStorageSync('zhongyi_chat_data');
				if (saved) {
					const data = JSON.parse(saved);
					this.messageList = data.messageList || [];
					this.conversationHistory = data.conversationHistory || [];
					this.currentSessionId = data.currentSessionId || '';
					this.settings = data.settings || { fontSize: 16, theme: 'light' };
					this.contextMemory = data.contextMemory || 0;
				}
				
				// 加载后端配置
				const backendURL = uni.getStorageSync('backend_url');
				if (backendURL) {
					this.baseURL = backendURL;
					this.backendConfig = backendURL;
				}
			} catch (e) {
				console.error('加载本地数据失败:', e);
			}
		},

		// 保存数据到本地
		saveToLocal() {
			const dataToSave = {
				messageList: this.messageList,
				conversationHistory: this.conversationHistory,
				currentSessionId: this.currentSessionId,
				settings: this.settings,
				contextMemory: this.contextMemory
			};
			uni.setStorageSync('zhongyi_chat_data', JSON.stringify(dataToSave));
		},

		// 检查后端配置
		checkBackendConfig() {
			if (!this.baseURL) {
				// 首次启动，提示配置
				setTimeout(() => {
					uni.showModal({
						title: '配置服务器地址',
						content: '首次使用，请先配置后端服务器地址。\n\n您可以在电脑上运行 ipconfig 查看IP地址',
						confirmText: '去配置',
						cancelText: '稍后',
						success: (res) => {
							if (res.confirm) {
								this.openSettingsPopup();
							} else {
								// 稍后提示
								setTimeout(() => {
									uni.showToast({
										title: '请在设置中配置服务器地址',
										icon: 'none',
										duration: 3000
									});
								}, 1000);
							}
						}
					});
				}, 1500);
			} else {
				// 已有配置，测试连接
				this.testNetworkConnection();
			}
		},

		// 自动发现后端地址
		async autoDiscoverBackend() {
			uni.showLoading({
				title: '正在搜索后端服务...'
			});
			
			// 常见的IP地址段
			const commonIPs = [
				'192.168.1.199', '192.168.1.200', '192.168.1.100',
				'192.168.0.1', '192.168.0.100', '192.168.0.199',
				'192.168.31.1', '192.168.31.100',
				'192.168.50.1', '192.168.50.100',
				'192.168.137.1', '192.168.43.1',
				'192.168.3.1', '192.168.3.100'
			];
			
			const port = 8000;
			const promises = commonIPs.map(ip => {
				return new Promise((resolve, reject) => {
					const url = `http://${ip}:${port}/`;
					uni.request({
						url: url,
						method: 'GET',
						timeout: 3000,
						success: (res) => {
							if (res.statusCode === 200) {
								resolve(url);
							} else {
								reject(new Error('状态码错误'));
							}
						},
						fail: () => {
							reject(new Error('请求失败'));
						}
					});
				});
			});
			
			try {
				const result = await Promise.any(promises);
				this.baseURL = result.replace('/api', '');
				this.backendConfig = this.baseURL;
				uni.setStorageSync('backend_url', this.baseURL);
				
				uni.hideLoading();
				uni.showToast({
					title: '发现可用后端服务',
					icon: 'success'
				});
				
				// 测试连接
				this.testNetworkConnection();
				
			} catch (error) {
				uni.hideLoading();
				uni.showToast({
					title: '未找到可用后端服务',
					icon: 'none'
				});
			}
		},

		// 测试网络连接
		async testNetworkConnection() {
			if (!this.baseURL) {
				uni.showToast({
					title: '请先配置服务器地址',
					icon: 'none',
					duration: 3000
				});
				this.openSettingsPopup();
				return;
			}
			
			try {
				const response = await uni.request({
					url: `${this.baseURL}/`,
					method: 'GET',
					timeout: 5000
				});
				
				if (response.statusCode === 200) {
					console.log('✅ 后端服务连接正常');
					// 加载会话列表
					this.loadAllSessions();
					return true;
				}
			} catch (error) {
				console.error('❌ 后端服务连接失败:', error);
				uni.showToast({
					title: '后端服务连接失败，请检查配置',
					icon: 'none',
					duration: 3000
				});
			}
			return false;
		},

		// 测试后端配置
		async testBackendConfig() {
			if (!this.backendConfig) {
				uni.showToast({
					title: '请输入服务器地址',
					icon: 'none'
				});
				return;
			}
			
			this.testingConnection = true;
			
			try {
				// 格式化URL
				let url = this.backendConfig.trim();
				if (!url.startsWith('http://') && !url.startsWith('https://')) {
					url = `http://${url}`;
				}
				
				const response = await uni.request({
					url: `${url}/`,
					method: 'GET',
					timeout: 5000
				});
				
				if (response.statusCode === 200) {
					uni.showToast({
						title: '连接成功',
						icon: 'success'
					});
					
					// 自动保存配置
					this.baseURL = url;
					uni.setStorageSync('backend_url', url);
					
					// 加载会话列表
					this.loadAllSessions();
				}
			} catch (error) {
				console.error('连接测试失败:', error);
				uni.showToast({
					title: '连接失败，请检查地址',
					icon: 'none'
				});
			} finally {
				this.testingConnection = false;
			}
		},

		// 保存后端配置
		saveBackendConfig() {
			if (!this.backendConfig) {
				uni.showToast({
					title: '请输入服务器地址',
					icon: 'none'
				});
				return;
			}
			
			let url = this.backendConfig.trim();
			if (!url.startsWith('http://') && !url.startsWith('https://')) {
				url = `http://${url}`;
			}
			
			this.baseURL = url;
			uni.setStorageSync('backend_url', url);
			
			uni.showToast({
				title: '配置已保存',
				icon: 'success'
			});
			
			// 自动测试连接
			setTimeout(() => {
				this.testBackendConfig();
			}, 1000);
		},

		// 发送消息
		async sendMessage() {
			const question = this.inputQuestion.trim();
			if (!question || this.loading) return;

			// 检查后端配置
			if (!this.baseURL) {
				uni.showModal({
					title: '未配置服务器地址',
					content: '请先配置后端服务器地址',
					confirmText: '去配置',
					cancelText: '取消',
					success: (res) => {
						if (res.confirm) {
							this.openSettingsPopup();
						}
					}
				});
				return;
			}

			// 添加用户消息
			const userMsg = {
				role: 'user',
				content: question,
				id: 'msg_' + Date.now() + '_user',
				timestamp: Date.now()
			};
			this.messageList.push(userMsg);

			this.inputQuestion = '';
			this.loading = true;
			this.scrollToBottom();

			try {
				const response = await uni.request({
					url: `${this.baseURL}/api/ask_zhongyi`,
					method: 'POST',
					header: {
						'Content-Type': 'application/json'
					},
					data: {
						question: question,
						session_id: this.currentSessionId || undefined
					},
					timeout: 60000
				});

				if (response.statusCode === 200) {
					const data = response.data.data;
					
					// 更新会话ID
					if (data.session_id && data.session_id !== this.currentSessionId) {
						this.currentSessionId = data.session_id;
					}
					
					// 更新上下文记忆
					if (data.context_memory !== undefined) {
						this.contextMemory = data.context_memory;
					}
					
					// 如果是历史查询，不添加到历史记录
					if (!data.is_history_query) {
						// 添加助手消息
						const assistantMsg = {
							role: 'assistant',
							content: data.answer,
							id: 'msg_' + Date.now() + '_assistant',
							timestamp: Date.now()
						};
						this.messageList.push(assistantMsg);
						
						// 添加到历史记录
						this.conversationHistory.push({
							question: question,
							answer_short: data.answer.length > 100 ? data.answer.substring(0, 100) + '...' : data.answer,
							answer: data.answer,
							time_str: new Date(userMsg.timestamp).toLocaleTimeString([], {
								hour: '2-digit',
								minute: '2-digit'
							}),
							messageId: userMsg.id
						});
					} else {
						// 历史查询也需要显示回答
						const assistantMsg = {
							role: 'assistant',
							content: data.answer,
							id: 'msg_' + Date.now() + '_assistant',
							timestamp: Date.now()
						};
						this.messageList.push(assistantMsg);
					}
					
					this.saveToLocal();
					
					// 刷新会话列表
					this.loadAllSessions();
					
				} else {
					throw new Error(`服务器错误: ${response.statusCode}`);
				}
				
			} catch (error) {
				console.error('请求失败:', error);
				
				// 检查是否是网络连接问题
				let errorMsg = '网络请求失败';
				if (error.errMsg && error.errMsg.includes('timeout')) {
					errorMsg = '请求超时，请稍后重试';
				} else if (error.errMsg && error.errMsg.includes('fail')) {
					errorMsg = '网络连接失败，请检查服务器配置';
				}
				
				// 添加错误消息
				const errorMsgObj = {
					role: 'assistant',
					content: `抱歉，暂时无法为您解答这个问题。\n\n错误信息: ${errorMsg}\n\n您可以尝试：\n1. 检查网络连接\n2. 在设置中重新配置服务器地址\n3. 稍后重试`,
					id: 'msg_' + Date.now() + '_error',
					timestamp: Date.now()
				};
				this.messageList.push(errorMsgObj);
				
				// 如果连接失败，提示用户检查配置
				if (error.errMsg && error.errMsg.includes('fail')) {
					setTimeout(() => {
						uni.showModal({
							title: '连接失败',
							content: '服务器连接失败，是否重新配置服务器地址？',
							confirmText: '重新配置',
							cancelText: '取消',
							success: (res) => {
								if (res.confirm) {
									this.openSettingsPopup();
								}
							}
						});
					}, 1000);
				}
			} finally {
				this.loading = false;
				this.scrollToBottom();
			}
		},

		// 复制消息
		copyMessage(text) {
			uni.setClipboardData({
				data: text,
				success: () => {
					uni.showToast({
						title: '已复制',
						icon: 'success'
					});
				}
			});
		},

		// 滚动到指定消息
		scrollToMessage(messageId) {
			this.scrollToId = messageId;
			this.showHistory = false;
			setTimeout(() => {
				uni.showToast({
					title: '已跳转',
					icon: 'success',
					duration: 1500
				});
				
				// 高亮效果
				const element = document.getElementById(messageId);
				if (element) {
					element.classList.add('highlighted');
					setTimeout(() => element.classList.remove('highlighted'), 2000);
				}
			}, 300);
		},

		// 滚动到底部
		scrollToBottom() {
			this.$nextTick(() => {
				setTimeout(() => {
					this.scrollTop = 999999;
				}, 100);
			});
		},

		// 切换主题
		toggleTheme() {
			this.settings.theme = this.settings.theme === 'light' ? 'dark' : 'light';
			this.saveSettings();
		},

		// 主题变化
		onThemeChange(e) {
			this.settings.theme = e.detail.value;
			this.saveSettings();
		},

		// 字体大小变化
		onFontSizeChange(e) {
			this.settings.fontSize = e.detail.value;
			this.saveSettings();
		},

		// 切换快捷问题面板
		toggleQuickQuestions() {
			this.isQuickQuestionsExpanded = !this.isQuickQuestionsExpanded;
		},

		// 选择快捷问题
		selectQuickQuestion(question) {
			this.inputQuestion = question;
		},

		// 格式化消息时间
		formatMessageTime(msg) {
			if (!msg.timestamp) return '';
			const date = new Date(msg.timestamp);
			return `${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`;
		},

		// 弹窗控制方法
		openHistoryPopup() {
			console.log('打开历史记录弹窗');
			this.showHistory = true;
		},
		
		closeHistoryPopup() {
			this.showHistory = false;
		},
		
		openSettingsPopup() {
			console.log('打开设置弹窗');
			// 将当前配置填入输入框
			this.backendConfig = this.baseURL || '';
			this.showSettings = true;
		},
		
		closeSettingsPopup() {
			this.showSettings = false;
		},
		
		openSessionsPopup() {
			console.log('打开会话管理弹窗');
			this.showSessions = true;
		},
		
		closeSessionsPopup() {
			this.showSessions = false;
		},

		// 创建新会话
		async createNewSession() {
			if (!this.baseURL) {
				uni.showModal({
					title: '未配置服务器地址',
					content: '请先配置后端服务器地址',
					confirmText: '去配置',
					cancelText: '取消',
					success: (res) => {
						if (res.confirm) {
							this.openSettingsPopup();
						}
					}
				});
				return;
			}
			
			this.creatingSession = true;
			try {
				const response = await uni.request({
					url: `${this.baseURL}/api/session/new`,
					method: 'GET',
					timeout: 10000
				});

				if (response.statusCode === 200) {
					const data = response.data.data;
					const newSessionId = data.session_id;
					
					// 清空当前会话
					this.messageList = [];
					this.conversationHistory = [];
					this.contextMemory = 0;
					this.currentSessionId = newSessionId;
					
					// 添加欢迎消息
					this.messageList.push({
						role: 'assistant',
						content: `🎉 新会话已创建！会话ID: ${newSessionId}\n\n我是您的中医养生朋友，有任何养生问题都可以问我。\n\n💾 我们的对话会被准确记录\n💭 我会记住最近3轮对话的上下文\n🌿 让我们的交流更自然、更连贯`,
						id: 'welcome_new',
						timestamp: Date.now()
					});
					
					// 保存到本地
					this.saveToLocal();
					
					// 重新加载会话列表
					await this.loadAllSessions();
					
					this.showSessions = false;
					
					uni.showToast({
						title: '新会话已创建',
						icon: 'success'
					});
					
				} else {
					throw new Error(`创建失败: ${response.statusCode}`);
				}
			} catch (error) {
				console.error('创建新会话失败:', error);
				uni.showToast({
					title: '创建会话失败',
					icon: 'none'
				});
			} finally {
				this.creatingSession = false;
			}
		},

		// 加载所有会话
		async loadAllSessions() {
			if (!this.baseURL) {
				return;
			}
			
			this.loadingSessions = true;
			try {
				const response = await uni.request({
					url: `${this.baseURL}/api/debug/sessions`,
					method: 'GET',
					timeout: 10000
				});

				if (response.statusCode === 200) {
					const data = response.data.data;
					this.sessionsList = data.sessions || [];
					
					// 如果没有当前会话，使用第一个会话
					if (!this.currentSessionId && this.sessionsList.length > 0) {
						this.currentSessionId = this.sessionsList[0].session_id;
						// 加载该会话的历史记录
						await this.loadSessionHistory(this.currentSessionId);
					}
				}
			} catch (error) {
				console.error('加载会话列表失败:', error);
				this.sessionsList = [];
			} finally {
				this.loadingSessions = false;
			}
		},

		// 加载会话历史
		async loadSessionHistory(sessionId) {
			if (!this.baseURL) {
				return;
			}
			
			try {
				const response = await uni.request({
					url: `${this.baseURL}/api/session/${sessionId}/history`,
					method: 'GET',
					data: { limit: 50 },
					timeout: 10000
				});

				if (response.statusCode === 200) {
					const data = response.data.data;
					const history = data.history || [];
					
					// 清空当前消息
					this.messageList = [];
					this.conversationHistory = [];
					
					// 重建消息列表和历史记录
					history.forEach(record => {
						const userMsgId = 'hist_msg_' + record.timestamp + '_user';
						const assistantMsgId = 'hist_msg_' + record.timestamp + '_assistant';
						
						// 添加用户消息
						this.messageList.push({
							role: 'user',
							content: record.question,
							id: userMsgId,
							timestamp: record.timestamp * 1000
						});
						
						// 添加助手消息
						this.messageList.push({
							role: 'assistant',
							content: record.answer,
							id: assistantMsgId,
							timestamp: record.timestamp * 1000
						});
						
						// 添加到历史记录
						this.conversationHistory.push({
							question: record.question,
							answer_short: record.answer_short,
							answer: record.answer,
							time_str: record.time_str,
							messageId: userMsgId
						});
					});
					
					// 更新上下文记忆
					this.contextMemory = data.context_count || 0;
					
					// 保存到本地
					this.saveToLocal();
				}
			} catch (error) {
				console.error('加载会话历史失败:', error);
			}
		},

		// 切换会话
		async switchSession(sessionId) {
			if (!this.baseURL) {
				uni.showModal({
					title: '未配置服务器地址',
					content: '请先配置后端服务器地址',
					confirmText: '去配置',
					cancelText: '取消',
					success: (res) => {
						if (res.confirm) {
							this.openSettingsPopup();
						}
					}
				});
				return;
			}
			
			if (sessionId === this.currentSessionId) {
				uni.showToast({
					title: '已经是当前会话',
					icon: 'none'
				});
				return;
			}
			
			try {
				// 清空当前会话
				this.messageList = [];
				this.conversationHistory = [];
				this.currentSessionId = sessionId;
				this.contextMemory = 0;
				
				// 加载新会话的历史记录
				await this.loadSessionHistory(sessionId);
				
				// 添加切换成功消息
				this.messageList.push({
					role: 'assistant',
					content: `✅ 已切换到会话 ${sessionId}\n\n我是您的中医养生朋友，让我们继续之前的对话吧。`,
					id: 'welcome_switch',
					timestamp: Date.now()
				});
				
				this.showSessions = false;
				
				uni.showToast({
					title: '已切换会话',
					icon: 'success'
				});
				
				// 滚动到顶部
				this.$nextTick(() => {
					this.scrollTop = 0;
				});
				
			} catch (error) {
				console.error('切换会话失败:', error);
				uni.showToast({
					title: '切换会话失败',
					icon: 'none'
				});
			}
		},

		// 清空当前历史
		async clearCurrentHistory() {
			if (!this.baseURL) {
				uni.showModal({
					title: '未配置服务器地址',
					content: '请先配置后端服务器地址',
					confirmText: '去配置',
					cancelText: '取消',
					success: (res) => {
						if (res.confirm) {
							this.openSettingsPopup();
						}
					}
				});
				return;
			}
			
			this.clearingHistory = true;
			try {
				const response = await uni.request({
					url: `${this.baseURL}/api/session/${this.currentSessionId}/history`,
					method: 'DELETE',
					timeout: 10000
				});

				if (response.statusCode === 200) {
					// 清空本地数据
					this.messageList = [];
					this.conversationHistory = [];
					this.contextMemory = 0;
					
					// 添加清空成功消息
					this.messageList.push({
						role: 'assistant',
						content: '📚 历史记录和上下文记忆已清空，新的对话即将开始！\n\n💭 现在我可以专注地记住我们新的对话上下文了\n🌿 有什么中医养生问题想问我吗？',
						id: 'clear_history',
						timestamp: Date.now()
					});
					
					// 保存到本地
					this.saveToLocal();
					
					this.showHistory = false;
					
					uni.showToast({
						title: '历史已清空',
						icon: 'success'
					});
				} else {
					throw new Error(`清空失败: ${response.statusCode}`);
				}
			} catch (error) {
				console.error('清空历史失败:', error);
				uni.showToast({
					title: '清空历史失败',
					icon: 'none'
				});
			} finally {
				this.clearingHistory = false;
			}
		},

		// 保存设置
		saveSettings() {
			this.saveToLocal();
			uni.showToast({
				title: '设置已保存',
				icon: 'success',
				duration: 2000
			});
		}
	}
};
</script>

<style>
/* 全局页面样式 */
page {
	width: 100%;
	height: 100%;
	background-color: #f5f5f5;
	box-sizing: border-box;
}
</style>

<style scoped>
/* 1. 顶部导航栏样式 */
.wx-header {
	width: 100%;
	background: linear-gradient(135deg, #2c3e50, #4a6491);
	position: fixed;
	top: 0;
	left: 0;
	z-index: 1000;
	box-shadow: 0 2rpx 10rpx rgba(0, 0, 0, 0.1);
	box-sizing: border-box;
}
.dark .wx-header {
	background: linear-gradient(135deg, #1a1a2e, #16213e);
}

.wx-nav-bar {
	display: flex;
	justify-content: space-between;
	align-items: center;
	padding: 0 20rpx;
	height: 80rpx;
	box-sizing: border-box;
}

/* 左侧按钮区 */
.wx-nav-left {
	flex: 1;
	display: flex;
	justify-content: flex-start;
	align-items: center;
}

.wx-button-group {
	display: flex;
	align-items: center;
	gap: 10rpx;
}

.wx-icon-btn {
	display: flex;
	align-items: center;
	gap: 4rpx;
	padding: 8rpx 12rpx;
	background: rgba(255, 255, 255, 0.15);
	border: 1rpx solid rgba(255, 255, 255, 0.3);
	border-radius: 20rpx;
	color: white;
	font-size: 24rpx;
	transition: all 0.2s ease;
	min-height: 50rpx;
	justify-content: center;
}

.wx-icon-btn:active {
	background: rgba(255, 255, 255, 0.25);
	transform: scale(0.95);
}

.wx-icon {
	font-size: 24rpx;
}

.wx-btn-text {
	font-size: 20rpx;
	font-weight: 500;
}

/* 中间Logo区 */
.wx-nav-center {
	flex: 1;
	display: flex;
	justify-content: center;
	align-items: center;
}

.wx-logo {
	display: flex;
	align-items: center;
	gap: 8rpx;
}

.wx-logo-icon {
	font-size: 30rpx;
}

.wx-logo-text {
	font-size: 26rpx;
	font-weight: bold;
	color: white;
	white-space: nowrap;
}

/* 右侧功能区 */
.wx-nav-right {
	flex: 1;
	display: flex;
	justify-content: flex-end;
	align-items: center;
}

/* 上下文徽章 */
.context-badge {
	background: rgba(255, 215, 0, 0.2);
	color: #ffd700;
	padding: 4rpx 12rpx;
	border-radius: 20rpx;
	font-size: 20rpx;
	margin-left: 10rpx;
	border: 1rpx solid rgba(255, 215, 0, 0.3);
	display: inline-block;
	animation: pulse 2s infinite;
}

@keyframes pulse {
	0%, 100% { opacity: 0.8; }
	50% { opacity: 1; }
}

/* 响应式调整 */
@media (max-width: 400px) {
	.wx-btn-text {
		display: none;
	}
	.wx-icon-btn {
		padding: 8rpx;
		min-width: 45rpx;
	}
	.wx-logo-text {
		font-size: 24rpx;
		max-width: 150rpx;
		overflow: hidden;
		text-overflow: ellipsis;
	}
}

/* 2. 调整聊天区域 */
.modern-chat-container {
	padding-top: 80rpx; /* 导航栏高度 */
	box-sizing: border-box;
	height: 100vh;
	overflow: hidden;
	background-color: #f5f5f5;
	display: flex;
	flex-direction: column;
	width: 100vw;
}
/* 深色主题 */
.modern-chat-container.dark {
	background-color: #1a1a2e;
	color: #e0e0e0;
}

/* 3. 聊天消息滚动区域 */
.modern-chat-content {
	flex: 1;
	overflow: hidden;
	padding: 20rpx;
	box-sizing: border-box;
}
/* 消息包装器 */
.message-wrapper {
	display: flex;
	margin-bottom: 30rpx;
}
.message-wrapper.user {
	justify-content: flex-end;
}
.message-wrapper.highlighted {
	animation: highlightPulse 2s ease;
	background: rgba(30, 136, 229, 0.1);
	border-radius: 12rpx;
	padding: 8rpx;
	margin: -8rpx;
}
@keyframes highlightPulse {
	0% { background: rgba(30, 136, 229, 0.2); }
	70% { background: rgba(30, 136, 229, 0.1); }
	100% { background: rgba(30, 136, 229, 0.1); }
}
/* 头像 */
.message-avatar {
	width: 80rpx;
	height: 80rpx;
	border-radius: 50%;
	display: flex;
	align-items: center;
	justify-content: center;
	font-weight: bold;
	font-size: 28rpx;
	color: white;
	flex-shrink: 0;
	margin: 0 20rpx;
}
.user-avatar {
	background: linear-gradient(135deg, #4caf50 0%, #2e7d32 100%);
}
.assistant-avatar {
	background: linear-gradient(135deg, #2196f3 0%, #1565c0 100%);
}
/* 气泡 */
.message-bubble {
	max-width: 70%;
	padding: 20rpx 30rpx;
	border-radius: 20rpx;
	line-height: 1.6;
	word-break: break-word;
	box-shadow: 0 2rpx 8rpx rgba(0, 0, 0, 0.1);
	position: relative;
}
.user-bubble {
	background: linear-gradient(135deg, #2196f3 0%, #1976d2 100%);
	color: white;
	border-bottom-right-radius: 8rpx;
}
.assistant-bubble {
	background: #f8f9fa;
	color: #212529;
	border: 1rpx solid #e9ecef;
	border-bottom-left-radius: 8rpx;
}
.dark .assistant-bubble {
	background: #0f3460;
	color: #e4e6eb;
	border-color: #1a1a2e;
}
/* 欢迎消息 */
.welcome-title {
	font-size: 32rpx;
	font-weight: bold;
	color: #1565c0;
	margin-bottom: 10rpx;
}
.dark .welcome-title {
	color: #64b5f6;
}
.welcome-desc {
	color: #666;
	display: block;
	margin-bottom: 20rpx;
}
.dark .welcome-desc {
	color: #aaa;
}
.feature-list {
	display: flex;
	flex-direction: column;
	gap: 8rpx;
	margin: 20rpx 0;
	padding: 16rpx;
	background: #f8f9fa;
	border-radius: 12rpx;
	border: 1rpx solid #e9ecef;
}
.dark .feature-list {
	background: #1a1a2e;
	border-color: #0f3460;
}
.feature-item {
	font-size: 24rpx;
	color: #495057;
}
.dark .feature-item {
	color: #adb5bd;
}
/* 消息时间和操作按钮 */
.message-time {
	font-size: 20rpx;
	color: #999;
	margin-top: 8rpx;
	text-align: right;
}
.message-actions {
	display: flex;
	justify-content: flex-end;
	margin-top: 10rpx;
}
.action-btn {
	padding: 8rpx 16rpx !important;
	font-size: 24rpx !important;
}
/* 加载动画 */
.typing {
	padding: 30rpx;
}
.typing-container {
	display: flex;
	align-items: center;
	gap: 15rpx;
}
.typing-text {
	font-size: 24rpx;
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
	gap: 8rpx;
}
.typing-dot {
	width: 12rpx;
	height: 12rpx;
	border-radius: 50%;
	background: #4caf50;
	animation: typingBounce 1.4s infinite ease-in-out both;
}
.typing-dot:nth-child(1) { animation-delay: -0.32s; }
.typing-dot:nth-child(2) { animation-delay: -0.16s; }
@keyframes typingBounce {
	0%,
	80%,
	100% {
		transform: scale(0.8);
		opacity: 0.5;
	}
	40% {
		transform: scale(1);
		opacity: 1;
	}
}

/* 4. 底部输入区域 */
.modern-input-area {
	background-color: white;
	border-top: 1rpx solid #e0e0e0;
	padding: 20rpx;
	flex-shrink: 0;
	display: flex;
	flex-direction: column;
	gap: 20rpx;
}
.dark .modern-input-area {
	background-color: #2d2d2d;
	border-top-color: #444;
}
/* 快捷问题面板 */
.quick-questions-panel {
	background-color: #f8f9fa;
	border-radius: 16rpx;
	padding: 20rpx;
	border: 1rpx solid #e0e0e0;
}
.dark .quick-questions-panel {
	background-color: #3d3d3d;
	border-color: #555;
}
.quick-questions-header {
	display: flex;
	justify-content: space-between;
	align-items: center;
	margin-bottom: 15rpx;
}
.quick-title {
	font-size: 28rpx;
	font-weight: 600;
	color: #333;
}
.dark .quick-title {
	color: #ddd;
}
.quick-toggle {
	font-size: 24rpx !important;
	padding: 8rpx 16rpx !important;
}
.quick-questions-grid {
	display: grid;
	grid-template-columns: repeat(auto-fill, minmax(280rpx, 1fr));
	gap: 10rpx;
}
.quick-question-btn {
	font-size: 24rpx !important;
	padding: 12rpx 20rpx !important;
	white-space: nowrap;
	overflow: hidden;
	text-overflow: ellipsis;
	text-align: left !important;
}
/* 输入框和发送按钮 */
.input-container {
	display: flex;
	align-items: flex-end;
	gap: 20rpx;
}
.modern-textarea {
	flex: 1;
	border: 1rpx solid #e0e0e0;
	border-radius: 40rpx;
	padding: 20rpx 30rpx;
	font-size: 28rpx;
	min-height: 80rpx;
	max-height: 200rpx;
	line-height: 1.5;
	background-color: white;
	color: #333;
	box-sizing: border-box;
}
.dark .modern-textarea {
	background-color: #3d3d3d;
	border-color: #555;
	color: #e0e0e0;
}
.send-btn {
	width: 160rpx;
	height: 80rpx;
	border-radius: 40rpx;
	font-size: 28rpx;
	font-weight: 600;
}
.send-btn:disabled {
	opacity: 0.5;
}
.input-tip {
	text-align: center;
	font-size: 20rpx;
	color: #757575;
	opacity: 0.8;
}
.dark .input-tip {
	color: #aaa;
}

/* 5. 弹窗样式 */
.popup-overlay {
	position: fixed;
	top: 0;
	left: 0;
	width: 100%;
	height: 100%;
	background-color: rgba(0, 0, 0, 0.5);
	z-index: 2000;
	display: flex;
	align-items: flex-end;
	justify-content: center;
}
.dark .popup-overlay {
	background-color: rgba(0, 0, 0, 0.7);
}
.popup-content {
	background-color: white;
	border-radius: 20rpx 20rpx 0 0;
	max-height: 80vh;
	width: 100%;
	display: flex;
	flex-direction: column;
	animation: slideUp 0.3s ease;
}
.dark .popup-content {
	background-color: #2d2d2d;
}
@keyframes slideUp {
	from { transform: translateY(100%); }
	to { transform: translateY(0); }
}
.popup-header {
	display: flex;
	justify-content: space-between;
	align-items: center;
	padding: 30rpx;
	border-bottom: 1rpx solid #e0e0e0;
}
.popup-title {
	font-size: 32rpx;
	font-weight: 600;
	color: #333;
}
.dark .popup-title {
	color: #e0e0e0;
}
.popup-close {
	font-size: 40rpx;
	color: #999;
	padding: 10rpx;
	background: none;
	border: none;
}
.popup-body {
	flex: 1;
	padding: 30rpx;
	overflow-y: auto;
	max-height: 60vh;
}
.popup-footer {
	display: flex;
	justify-content: flex-end;
	gap: 20rpx;
	padding: 30rpx;
	border-top: 1rpx solid #e0e0e0;
}
.footer-btn {
	min-width: 140rpx;
}
/* 加载动画 */
.loading-sessions {
	text-align: center;
	padding: 40rpx 20rpx;
	display: flex;
	flex-direction: column;
	align-items: center;
	gap: 12rpx;
}
.loading-icon {
	font-size: 48rpx;
	opacity: 0.5;
	animation: spin 1s linear infinite;
}
@keyframes spin {
	from { transform: rotate(0deg); }
	to { transform: rotate(360deg); }
}
/* 历史记录项 */
.empty-history {
	text-align: center;
	padding: 40rpx 20rpx;
	color: #757575;
	font-style: italic;
	display: flex;
	flex-direction: column;
	align-items: center;
	gap: 12rpx;
}
.empty-icon {
	font-size: 48rpx;
	opacity: 0.5;
}
.history-record {
	padding: 20rpx;
	border: 1rpx solid #e0e0e0;
	border-radius: 12rpx;
	background: #f8f9fa;
	transition: all 0.3s ease;
	cursor: default;
	margin-bottom: 15rpx;
}
.dark .history-record {
	background: #0f3460;
	border-color: #1a1a2e;
	color: #e4e6eb;
}
.history-record.clickable {
	cursor: pointer;
}
.history-record.clickable:active {
	transform: translateY(-2rpx);
	box-shadow: 0 4rpx 12rpx rgba(0, 0, 0, 0.1);
	border-color: #2196f3;
	background: #e3f2fd;
}
.dark .history-record.clickable:active {
	background: #1a1a2e;
	border-color: #2196f3;
}
.history-question {
	font-weight: 500;
	margin-bottom: 8rpx;
	color: #212529;
	display: flex;
	justify-content: space-between;
	align-items: flex-start;
	gap: 12rpx;
}
.dark .history-question {
	color: #e4e6eb;
}
.jump-link {
	font-size: 20rpx;
	color: #2196f3;
	background: rgba(33, 150, 243, 0.1);
	padding: 4rpx 8rpx;
	border-radius: 20rpx;
	font-weight: 600;
	transition: all 0.3s ease;
	border: 1rpx solid rgba(33, 150, 243, 0.2);
	flex-shrink: 0;
}
.history-record.clickable:active .jump-link {
	background: rgba(33, 150, 243, 0.2);
	border-color: rgba(33, 150, 243, 0.3);
	transform: translateX(2rpx);
}
.history-answer {
	color: #495057;
	font-size: 24rpx;
	line-height: 1.4;
	margin-bottom: 8rpx;
}
.dark .history-answer {
	color: #adb5bd;
}
.history-time {
	font-size: 20rpx;
	color: #757575;
	text-align: right;
}
.dark .history-time {
	color: #8d99ae;
}
/* 会话记录项 */
.session-record {
	padding: 20rpx;
	border: 1rpx solid #e0e0e0;
	border-radius: 12rpx;
	background: #f8f9fa;
	margin-bottom: 15rpx;
	transition: all 0.3s ease;
}
.dark .session-record {
	background: #0f3460;
	border-color: #1a1a2e;
	color: #e4e6eb;
}
.session-record:active {
	transform: translateY(-2rpx);
	box-shadow: 0 4rpx 12rpx rgba(0, 0, 0, 0.1);
	border-color: #2196f3;
	background: #e3f2fd;
}
.dark .session-record:active {
	background: #1a1a2e;
	border-color: #2196f3;
}
.session-id {
	font-size: 24rpx;
	margin-bottom: 8rpx;
	display: flex;
	align-items: center;
	gap: 8rpx;
}
.session-code {
	font-family: monospace;
	background: rgba(0, 0, 0, 0.05);
	padding: 4rpx 8rpx;
	border-radius: 6rpx;
	font-size: 20rpx;
}
.dark .session-code {
	background: rgba(255, 255, 255, 0.1);
}
.session-time {
	font-size: 20rpx;
	color: #666;
	margin-bottom: 8rpx;
}
.dark .session-time {
	color: #aaa;
}
.session-meta {
	display: flex;
	gap: 15rpx;
	margin-bottom: 12rpx;
}
.session-meta-item {
	font-size: 20rpx;
	color: #666;
	background: rgba(0, 0, 0, 0.05);
	padding: 4rpx 8rpx;
	border-radius: 6rpx;
}
.dark .session-meta-item {
	color: #aaa;
	background: rgba(255, 255, 255, 0.1);
}
.session-actions {
	display: flex;
	justify-content: flex-end;
}
.session-action-btn {
	padding: 8rpx 16rpx !important;
	font-size: 24rpx !important;
}
/* 设置面板 */
.settings-panel {
	display: flex;
	flex-direction: column;
	gap: 30rpx;
}
.setting-item {
	display: flex;
	flex-direction: column;
	gap: 15rpx;
}
.setting-label {
	font-size: 28rpx;
	font-weight: 500;
	color: #495057;
}
.dark .setting-label {
	color: #adb5bd;
}
.setting-control {
	width: 100%;
}
.theme-radio-group {
	display: flex;
	flex-direction: column;
	gap: 20rpx;
}
.radio-item {
	display: flex;
	align-items: center;
	gap: 10rpx;
	font-size: 28rpx;
	color: #495057;
}
.dark .radio-item {
	color: #adb5bd;
}
</style>