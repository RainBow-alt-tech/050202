(function() {
    'use strict';

    const AppState = {
        currentUser: null,
        currentPage: 'home',
        currentPollId: null,
        submittingForms: new Set()
    };

    const DOMCache = {
        authLinks: null,
        userLinks: null,
        userAvatar: null,
        navItemsAuth: null
    };

    const Validators = {
        required: (value) => {
            if (!value || (typeof value === 'string' && value.trim() === '')) {
                return '此字段为必填项';
            }
            return null;
        },

        minLength: (min) => (value) => {
            if (value && value.length < min) {
                return `至少需要 ${min} 个字符`;
            }
            return null;
        },

        maxLength: (max) => (value) => {
            if (value && value.length > max) {
                return `最多 ${max} 个字符`;
            }
            return null;
        },

        email: (value) => {
            if (!value) return null;
            const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
            if (!emailRegex.test(value)) {
                return '请输入有效的邮箱地址';
            }
            return null;
        },

        passwordMatch: (confirmValue) => (value) => {
            if (value !== confirmValue) {
                return '两次输入的密码不一致';
            }
            return null;
        },

        futureDateTime: (value) => {
            if (!value) return null;
            const selected = new Date(value);
            const now = new Date();
            if (selected <= now) {
                return '请选择未来的时间';
            }
            return null;
        },

        uniqueOptions: (options) => {
            if (!options || options.length < 2) {
                return '至少需要2个选项';
            }
            const texts = options.map(o => o.trim()).filter(t => t.length > 0);
            if (texts.length < 2) {
                return '选项内容不能为空';
            }
            const unique = new Set(texts);
            if (unique.size !== texts.length) {
                return '选项内容不能重复';
            }
            return null;
        }
    };

    const UIHelpers = {
        showToast: function(message, type = 'success') {
            const existing = document.querySelector('.toast');
            if (existing) {
                existing.remove();
            }

            const toast = document.createElement('div');
            toast.className = `toast toast-${type}`;
            toast.textContent = message;
            document.body.appendChild(toast);

            setTimeout(() => {
                toast.remove();
            }, 3000);
        },

        showPage: function(pageId) {
            document.querySelectorAll('.page').forEach(page => {
                page.classList.remove('active');
            });
            const targetPage = document.getElementById(pageId);
            if (targetPage) {
                targetPage.classList.add('active');
            }
            AppState.currentPage = pageId;
        },

        openModal: function(modalId) {
            const modal = document.getElementById(modalId);
            if (modal) {
                modal.classList.add('active');
                this.clearFormErrors(modal.querySelector('form'));
            }
        },

        closeModal: function(modalId) {
            const modal = document.getElementById(modalId);
            if (modal) {
                modal.classList.remove('active');
            }
        },

        switchAuthModal: function(target) {
            this.closeModal(target === 'login' ? 'register-modal' : 'login-modal');
            this.openModal(target === 'login' ? 'login-modal' : 'register-modal');
        },

        formatDate: function(dateStr) {
            if (!dateStr) return '-';
            const date = new Date(dateStr);
            return date.toLocaleString('zh-CN', {
                year: 'numeric',
                month: '2-digit',
                day: '2-digit',
                hour: '2-digit',
                minute: '2-digit'
            });
        },

        showFormError: function(form, fieldName, message) {
            const input = form.querySelector(`[name="${fieldName}"]`);
            const errorEl = form.querySelector(`[data-error="${fieldName}"]`);
            
            if (input) {
                input.classList.add('error');
            }
            if (errorEl) {
                errorEl.textContent = message;
                errorEl.classList.remove('hidden');
            }
        },

        clearFormErrors: function(form) {
            if (!form) return;
            form.querySelectorAll('.form-input.error, .form-select.error, .form-textarea.error').forEach(el => {
                el.classList.remove('error');
            });
            form.querySelectorAll('.form-error').forEach(el => {
                el.classList.add('hidden');
                el.textContent = '';
            });
        },

        setButtonLoading: function(btn, loading, originalText = null) {
            if (!btn) return;
            
            if (loading) {
                btn.disabled = true;
                btn.classList.add('btn-loading');
                if (originalText) {
                    btn.dataset.originalText = originalText;
                }
            } else {
                btn.disabled = false;
                btn.classList.remove('btn-loading');
                if (btn.dataset.originalText) {
                    btn.textContent = btn.dataset.originalText;
                }
            }
        },

        renderLoading: function(container) {
            container.innerHTML = `
                <div class="loading-container">
                    <span class="loading"></span>
                    <span style="margin-left: 12px;">加载中...</span>
                </div>
            `;
        },

        renderEmptyState: function(container, icon, title, text, actionBtn = null) {
            let html = `
                <div class="empty-state">
                    <div class="empty-state-icon">${icon}</div>
                    <div class="empty-state-title">${title}</div>
                    <div class="empty-state-text">${text}</div>
            `;
            
            if (actionBtn) {
                html += actionBtn;
            }
            
            html += '</div>';
            container.innerHTML = html;
        },

        renderErrorMessage: function(message) {
            return `
                <div class="error-message">${message}</div>
            `;
        }
    };

    const NavManager = {
        init: function() {
            DOMCache.authLinks = document.getElementById('auth-links');
            DOMCache.userLinks = document.getElementById('user-links');
            DOMCache.userAvatar = document.getElementById('user-avatar');
            DOMCache.navItemsAuth = document.querySelectorAll('.nav-item-auth');
        },

        update: function() {
            const isLoggedIn = api.isLoggedIn();
            
            if (isLoggedIn) {
                if (DOMCache.authLinks) {
                    DOMCache.authLinks.classList.add('hidden');
                }
                if (DOMCache.userLinks) {
                    DOMCache.userLinks.classList.remove('hidden');
                }
                if (DOMCache.navItemsAuth) {
                    DOMCache.navItemsAuth.forEach(el => {
                        el.classList.remove('hidden');
                    });
                }
                if (AppState.currentUser && DOMCache.userAvatar) {
                    DOMCache.userAvatar.textContent = AppState.currentUser.username[0].toUpperCase();
                }
            } else {
                if (DOMCache.authLinks) {
                    DOMCache.authLinks.classList.remove('hidden');
                }
                if (DOMCache.userLinks) {
                    DOMCache.userLinks.classList.add('hidden');
                }
                if (DOMCache.navItemsAuth) {
                    DOMCache.navItemsAuth.forEach(el => {
                        el.classList.add('hidden');
                    });
                }
            }
        },

        checkProtectedPage: function(pageId) {
            const protectedPages = ['create-poll', 'my-polls'];
            
            if (protectedPages.includes(pageId) && !api.isLoggedIn()) {
                UIHelpers.showToast('请先登录', 'warning');
                UIHelpers.openModal('login-modal');
                return false;
            }
            return true;
        }
    };

    const PollManager = {
        async loadPolls: function() {
            const container = document.getElementById('polls-list');
            if (!container) return;

            UIHelpers.renderLoading(container);

            try {
                const polls = await api.get('/api/polls?is_active=true');

                if (polls.length === 0) {
                    UIHelpers.renderEmptyState(
                        container,
                        '📋',
                        '暂无投票',
                        '快来创建第一个投票吧！'
                    );
                    return;
                }

                container.innerHTML = polls.map(poll => {
                    const isSingle = poll.vote_type === 'single';
                    const now = new Date();
                    const actuallyActive = poll.is_active && 
                        (!poll.end_time || new Date(poll.end_time) > now);

                    return `
                        <div class="poll-item" data-poll-id="${poll.id}">
                            <div class="poll-item-header">
                                <div>
                                    <div class="poll-item-title">${this.escapeHtml(poll.title)}</div>
                                    ${poll.description ? `<div class="text-secondary">${this.escapeHtml(poll.description)}</div>` : ''}
                                </div>
                                <span class="badge ${actuallyActive ? 'badge-success' : 'badge-secondary'}">
                                    ${actuallyActive ? '进行中' : '已结束'}
                                </span>
                            </div>
                            <div class="poll-item-meta">
                                <span>
                                    <span class="badge ${isSingle ? 'badge-info' : 'badge-warning'}">
                                        ${isSingle ? '单选' : '多选'}
                                    </span>
                                </span>
                                <span>🗳️ ${poll.total_votes} 票</span>
                                <span>📅 ${UIHelpers.formatDate(poll.created_at)}</span>
                                ${poll.end_time ? `<span>⏰ 截止: ${UIHelpers.formatDate(poll.end_time)}</span>` : ''}
                            </div>
                        </div>
                    `;
                }).join('');

                container.querySelectorAll('.poll-item').forEach(item => {
                    item.addEventListener('click', () => {
                        const pollId = parseInt(item.dataset.pollId);
                        this.goToPollDetail(pollId);
                    });
                });

            } catch (error) {
                UIHelpers.renderEmptyState(
                    container,
                    '😢',
                    '加载失败',
                    error.message,
                    `<button class="btn btn-primary mt-4" onclick="PollManager.loadPolls()">重试</button>`
                );
            }
        },

        goToPollDetail: function(pollId) {
            AppState.currentPollId = pollId;
            UIHelpers.showPage('poll-detail');
            this.loadPollDetail(pollId);
        },

        async loadPollDetail: function(pollId) {
            const container = document.getElementById('poll-detail-content');
            if (!container) return;

            UIHelpers.renderLoading(container);

            try {
                const poll = await api.get(`/api/polls/${pollId}`);
                const voteStatus = await api.get(`/api/vote/${pollId}/check`).catch(() => ({ has_voted: false }));

                const now = new Date();
                const actuallyActive = poll.is_active && 
                    (!poll.end_time || new Date(poll.end_time) > now);
                
                const isCreator = AppState.currentUser && AppState.currentUser.id === poll.created_by;
                const isAdmin = AppState.currentUser && AppState.currentUser.role === 'admin';
                const canEdit = isCreator || isAdmin;
                const canVote = actuallyActive && !voteStatus.has_voted;
                const isSingle = poll.vote_type === 'single';

                let resultHtml = '';
                let showResults = false;

                if (poll.result_visibility === 'public') {
                    showResults = true;
                } else if (poll.result_visibility === 'after_vote' && voteStatus.has_voted) {
                    showResults = true;
                } else if (poll.result_visibility === 'private' && canEdit) {
                    showResults = true;
                }

                if (showResults) {
                    try {
                        const results = await api.get(`/api/vote/${pollId}/results`);
                        resultHtml = this.renderResults(results);
                    } catch (e) {
                        if (e.status !== 403) {
                            console.error(e);
                        }
                    }
                }

                let votedBanner = '';
                if (voteStatus.has_voted) {
                    votedBanner = `
                        <div class="voted-banner">
                            <div class="voted-banner-text">✅ 您已完成投票</div>
                        </div>
                    `;
                }

                let votingSection = '';
                if (actuallyActive && !voteStatus.has_voted) {
                    votingSection = `
                        <div class="card">
                            <div class="card-header">
                                <div class="card-title">请选择${isSingle ? '' : `（最多${poll.max_choices}项）`}</div>
                            </div>
                            <div class="options-list" id="vote-options">
                                ${poll.options.map((opt, idx) => `
                                    <div class="option-item" data-option-id="${opt.id}">
                                        <div class="${isSingle ? 'option-radio' : 'option-checkbox'}">
                                            ${isSingle ? '<span class="radio-symbol"></span>' : '<span class="checkbox-symbol"></span>'}
                                        </div>
                                        <div class="option-text">${this.escapeHtml(opt.text)}</div>
                                    </div>
                                `).join('')}
                            </div>
                            <button class="btn btn-primary w-full mt-5" id="submit-vote-btn" data-poll-id="${pollId}" data-is-single="${isSingle}" data-max-choices="${poll.max_choices}">
                                提交投票
                            </button>
                        </div>
                    `;
                }

                container.innerHTML = `
                    <div class="card">
                        <div class="poll-detail-header">
                            <div class="poll-detail-info">
                                <h1 class="poll-detail-title">${this.escapeHtml(poll.title)}</h1>
                                ${poll.description ? `<p class="poll-detail-description">${this.escapeHtml(poll.description)}</p>` : ''}
                                <div class="poll-detail-meta">
                                    <span class="badge ${actuallyActive ? 'badge-success' : 'badge-secondary'}">
                                        ${actuallyActive ? '进行中' : '已结束'}
                                    </span>
                                    <span class="badge ${isSingle ? 'badge-info' : 'badge-warning'}">
                                        ${isSingle ? '单选' : `多选(最多${poll.max_choices}项)`}
                                    </span>
                                    <span class="badge badge-info">
                                        结果: ${this.getResultVisibilityLabel(poll.result_visibility)}
                                    </span>
                                    <span>🗳️ ${poll.total_votes} 票</span>
                                    ${poll.end_time ? `<span>⏰ 截止: ${UIHelpers.formatDate(poll.end_time)}</span>` : ''}
                                </div>
                            </div>
                            <div class="poll-detail-actions">
                                <button class="btn btn-secondary" onclick="PollManager.goBackToList()">返回</button>
                            </div>
                        </div>
                    </div>
                    
                    ${votedBanner}
                    ${votingSection}
                    ${resultHtml}
                `;

                this.bindVotingEvents();

            } catch (error) {
                UIHelpers.renderEmptyState(
                    container,
                    '😢',
                    '加载失败',
                    error.message,
                    `<button class="btn btn-primary mt-4" onclick="PollManager.goBackToList()">返回列表</button>`
                );
            }
        },

        goBackToList: function() {
            UIHelpers.showPage('home');
            this.loadPolls();
        },

        bindVotingEvents: function() {
            const optionsContainer = document.getElementById('vote-options');
            const submitBtn = document.getElementById('submit-vote-btn');

            if (!optionsContainer || !submitBtn) return;

            const isSingle = submitBtn.dataset.isSingle === 'true';
            const maxChoices = parseInt(submitBtn.dataset.maxChoices);
            const pollId = parseInt(submitBtn.dataset.pollId);

            optionsContainer.querySelectorAll('.option-item').forEach(option => {
                option.addEventListener('click', () => {
                    this.toggleOption(option, isSingle, maxChoices, optionsContainer);
                });
            });

            submitBtn.addEventListener('click', async () => {
                await this.submitVote(pollId, isSingle, maxChoices, optionsContainer, submitBtn);
            });
        },

        toggleOption: function(element, isSingle, maxChoices, container) {
            if (isSingle) {
                container.querySelectorAll('.option-item').forEach(opt => {
                    opt.classList.remove('selected');
                });
                element.classList.add('selected');
            } else {
                const selectedCount = container.querySelectorAll('.option-item.selected').length;
                
                if (element.classList.contains('selected')) {
                    element.classList.remove('selected');
                } else if (selectedCount < maxChoices) {
                    element.classList.add('selected');
                } else {
                    UIHelpers.showToast(`最多只能选择 ${maxChoices} 项`, 'warning');
                }
            }
        },

        async submitVote: function(pollId, isSingle, maxChoices, optionsContainer, submitBtn) {
            const selectedOptions = optionsContainer.querySelectorAll('.option-item.selected');
            
            if (selectedOptions.length === 0) {
                UIHelpers.showToast('请至少选择一个选项', 'warning');
                return;
            }

            const formKey = `vote-${pollId}`;
            if (AppState.submittingForms.has(formKey)) {
                return;
            }

            AppState.submittingForms.add(formKey);

            const originalText = submitBtn.textContent;
            UIHelpers.setButtonLoading(submitBtn, true, originalText);

            try {
                const optionIds = Array.from(selectedOptions).map(el => parseInt(el.dataset.optionId));
                
                await api.post(`/api/vote/${pollId}`, { option_ids: optionIds });
                
                UIHelpers.showToast('投票成功！');
                this.loadPollDetail(pollId);

            } catch (error) {
                UIHelpers.showToast(error.message, 'error');
                UIHelpers.setButtonLoading(submitBtn, false);
            } finally {
                AppState.submittingForms.delete(formKey);
            }
        },

        renderResults: function(results) {
            return `
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">投票结果</div>
                        <div class="badge badge-info">共 ${results.total_votes} 票</div>
                    </div>
                    <div class="options-list">
                        ${results.options.map(opt => `
                            <div class="option-item" style="cursor: default;">
                                <div class="option-result" style="flex: 1;">
                                    <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
                                        <span style="font-weight: 500;">${this.escapeHtml(opt.text)}</span>
                                        <span class="text-secondary">
                                            ${opt.vote_count} 票 (${opt.percentage}%)
                                        </span>
                                    </div>
                                    <div class="progress-bar">
                                        <div class="progress-fill" style="width: ${opt.percentage}%;"></div>
                                    </div>
                                </div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `;
        },

        getResultVisibilityLabel: function(visibility) {
            const labels = {
                'public': '公开',
                'private': '私有',
                'after_vote': '投票后可见'
            };
            return labels[visibility] || visibility;
        },

        escapeHtml: function(text) {
            if (!text) return '';
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }
    };

    const CreatePollManager = {
        optionCount: 2,

        init: function() {
            const voteTypeSelect = document.getElementById('vote-type');
            const maxChoicesGroup = document.getElementById('max-choices-group');
            const addOptionBtn = document.getElementById('add-option-btn');

            if (voteTypeSelect && maxChoicesGroup) {
                voteTypeSelect.addEventListener('change', () => {
                    if (voteTypeSelect.value === 'multiple') {
                        maxChoicesGroup.classList.remove('hidden');
                    } else {
                        maxChoicesGroup.classList.add('hidden');
                    }
                });
            }

            if (addOptionBtn) {
                addOptionBtn.addEventListener('click', () => this.addOption());
            }

            this.initDateTimeInput();
        },

        initDateTimeInput: function() {
            const endTimeInput = document.getElementById('end-time-input');
            if (!endTimeInput) return;

            const now = new Date();
            now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
            const minDatetime = now.toISOString().slice(0, 16);
            endTimeInput.min = minDatetime;
        },

        reset: function() {
            this.optionCount = 2;
            const container = document.getElementById('create-options');
            const form = document.getElementById('create-poll-form');
            
            if (container) {
                container.innerHTML = `
                    <div class="option-input-group">
                        <input type="text" class="form-input" placeholder="选项 1">
                    </div>
                    <div class="option-input-group">
                        <input type="text" class="form-input" placeholder="选项 2">
                    </div>
                `;
            }

            if (form) {
                form.reset();
                UIHelpers.clearFormErrors(form);
                const maxChoicesGroup = document.getElementById('max-choices-group');
                if (maxChoicesGroup) {
                    maxChoicesGroup.classList.add('hidden');
                }
            }
        },

        addOption: function() {
            this.optionCount++;
            const container = document.getElementById('create-options');
            if (!container) return;

            const newGroup = document.createElement('div');
            newGroup.className = 'option-input-group';
            newGroup.innerHTML = `
                <input type="text" class="form-input" placeholder="选项 ${this.optionCount}">
                <button type="button" class="btn btn-danger" onclick="this.parentElement.remove()">×</button>
            `;
            
            container.insertBefore(newGroup, container.lastElementChild);
        },

        validate: function(form) {
            UIHelpers.clearFormErrors(form);
            
            const formData = new FormData(form);
            let isValid = true;

            const title = formData.get('title');
            const titleError = Validators.required(title) || Validators.minLength(2)(title) || Validators.maxLength(200)(title);
            if (titleError) {
                UIHelpers.showFormError(form, 'title', titleError);
                isValid = false;
            }

            const email = formData.get('email');
            if (email) {
                const emailError = Validators.email(email);
                if (emailError) {
                    UIHelpers.showFormError(form, 'email', emailError);
                    isValid = false;
                }
            }

            const endTime = formData.get('end_time');
            if (endTime) {
                const timeError = Validators.futureDateTime(endTime);
                if (timeError) {
                    UIHelpers.showFormError(form, 'end_time', timeError);
                    isValid = false;
                }
            }

            const optionInputs = form.querySelectorAll('#create-options .option-input-group input[type="text"]');
            const options = Array.from(optionInputs).map(input => input.value);
            const optionsError = Validators.uniqueOptions(options);
            if (optionsError) {
                const errorEl = form.querySelector('[data-error="options"]');
                if (errorEl) {
                    errorEl.textContent = optionsError;
                    errorEl.classList.remove('hidden');
                }
                isValid = false;
            }

            return isValid;
        },

        async submit: function(form, btn) {
            const formKey = 'create-poll';
            if (AppState.submittingForms.has(formKey)) {
                return;
            }

            if (!this.validate(form)) {
                return;
            }

            AppState.submittingForms.add(formKey);

            const originalText = btn.textContent;
            UIHelpers.setButtonLoading(btn, true, originalText);

            try {
                const formData = new FormData(form);
                const voteType = formData.get('vote_type');
                
                const optionInputs = form.querySelectorAll('#create-options .option-input-group input[type="text"]');
                const options = Array.from(optionInputs)
                    .map(input => input.value.trim())
                    .filter(text => text.length > 0)
                    .map(text => ({ text }));

                let endTime = formData.get('end_time');
                if (endTime) {
                    endTime = new Date(endTime).toISOString();
                }

                const data = {
                    title: formData.get('title').trim(),
                    description: formData.get('description')?.trim() || undefined,
                    vote_type: voteType,
                    max_choices: voteType === 'multiple' ? parseInt(formData.get('max_choices')) : 1,
                    is_anonymous: form.querySelector('[name="is_anonymous"]').checked,
                    allow_guest: form.querySelector('[name="allow_guest"]').checked,
                    result_visibility: formData.get('result_visibility'),
                    end_time: endTime || null,
                    options: options
                };

                const poll = await api.post('/api/polls', data);
                
                UIHelpers.showToast('投票创建成功！');
                this.reset();
                PollManager.goToPollDetail(poll.id);

            } catch (error) {
                UIHelpers.showToast(error.message, 'error');
            } finally {
                UIHelpers.setButtonLoading(btn, false);
                AppState.submittingForms.delete(formKey);
            }
        }
    };

    const AuthManager = {
        async loadCurrentUser: function() {
            if (!api.isLoggedIn()) {
                AppState.currentUser = null;
                NavManager.update();
                return;
            }

            try {
                AppState.currentUser = await api.get('/api/auth/me');
                NavManager.update();
            } catch (error) {
                api.clearToken();
                AppState.currentUser = null;
                NavManager.update();
            }
        },

        validateLogin: function(form) {
            UIHelpers.clearFormErrors(form);
            const formData = new FormData(form);
            let isValid = true;

            const username = formData.get('username');
            if (!username || username.trim() === '') {
                UIHelpers.showFormError(form, 'username', '请输入用户名');
                isValid = false;
            }

            const password = formData.get('password');
            if (!password) {
                UIHelpers.showFormError(form, 'password', '请输入密码');
                isValid = false;
            }

            return isValid;
        },

        validateRegister: function(form) {
            UIHelpers.clearFormErrors(form);
            const formData = new FormData(form);
            let isValid = true;

            const username = formData.get('username');
            const usernameError = Validators.required(username) || 
                Validators.minLength(2)(username) || 
                Validators.maxLength(50)(username);
            if (usernameError) {
                UIHelpers.showFormError(form, 'username', usernameError);
                isValid = false;
            }

            const email = formData.get('email');
            if (email) {
                const emailError = Validators.email(email);
                if (emailError) {
                    UIHelpers.showFormError(form, 'email', emailError);
                    isValid = false;
                }
            }

            const password = formData.get('password');
            const passwordError = Validators.required(password) || Validators.minLength(6)(password);
            if (passwordError) {
                UIHelpers.showFormError(form, 'password', passwordError);
                isValid = false;
            }

            const confirmPassword = formData.get('confirm_password');
            const confirmError = Validators.passwordMatch(password)(confirmPassword);
            if (confirmError) {
                UIHelpers.showFormError(form, 'confirm_password', confirmError);
                isValid = false;
            }

            return isValid;
        },

        async handleLogin: function(form, btn) {
            const formKey = 'login';
            if (AppState.submittingForms.has(formKey)) return;

            if (!this.validateLogin(form)) return;

            AppState.submittingForms.add(formKey);
            const originalText = btn.textContent;
            UIHelpers.setButtonLoading(btn, true, originalText);

            try {
                const formData = new FormData(form);
                const data = await api.post('/api/auth/login', {
                    username: formData.get('username'),
                    password: formData.get('password')
                });

                api.setToken(data.access_token);
                AppState.currentUser = data.user;

                UIHelpers.closeModal('login-modal');
                form.reset();
                NavManager.update();
                UIHelpers.showToast('登录成功！');

            } catch (error) {
                UIHelpers.showToast(error.message, 'error');
            } finally {
                UIHelpers.setButtonLoading(btn, false);
                AppState.submittingForms.delete(formKey);
            }
        },

        async handleRegister: function(form, btn) {
            const formKey = 'register';
            if (AppState.submittingForms.has(formKey)) return;

            if (!this.validateRegister(form)) return;

            AppState.submittingForms.add(formKey);
            const originalText = btn.textContent;
            UIHelpers.setButtonLoading(btn, true, originalText);

            try {
                const formData = new FormData(form);
                const data = await api.post('/api/auth/register', {
                    username: formData.get('username'),
                    email: formData.get('email') || undefined,
                    password: formData.get('password')
                });

                api.setToken(data.access_token);
                AppState.currentUser = data.user;

                UIHelpers.closeModal('register-modal');
                form.reset();
                NavManager.update();
                UIHelpers.showToast('注册成功！');

            } catch (error) {
                UIHelpers.showToast(error.message, 'error');
            } finally {
                UIHelpers.setButtonLoading(btn, false);
                AppState.submittingForms.delete(formKey);
            }
        },

        handleLogout: function() {
            api.clearToken();
            AppState.currentUser = null;
            NavManager.update();
            UIHelpers.showPage('home');
            PollManager.loadPolls();
            UIHelpers.showToast('已退出登录');
        }
    };

    const EventBindings = {
        init: function() {
            document.querySelectorAll('.navbar-brand, .navbar-links a[data-page]').forEach(el => {
                el.addEventListener('click', (e) => {
                    e.preventDefault();
                    const pageId = el.dataset.page || 'home';
                    
                    if (!NavManager.checkProtectedPage(pageId)) {
                        return;
                    }

                    UIHelpers.showPage(pageId);
                    
                    if (pageId === 'home') {
                        PollManager.loadPolls();
                    } else if (pageId === 'create-poll') {
                        CreatePollManager.reset();
                        CreatePollManager.init();
                    } else if (pageId === 'my-polls') {
                        this.loadMyPolls();
                    }
                });
            });

            document.getElementById('login-form').addEventListener('submit', async (e) => {
                e.preventDefault();
                const btn = e.target.querySelector('button[type="submit"]');
                await AuthManager.handleLogin(e.target, btn);
            });

            document.getElementById('register-form').addEventListener('submit', async (e) => {
                e.preventDefault();
                const btn = e.target.querySelector('button[type="submit"]');
                await AuthManager.handleRegister(e.target, btn);
            });

            document.getElementById('create-poll-form').addEventListener('submit', async (e) => {
                e.preventDefault();
                const btn = e.target.querySelector('button[type="submit"]');
                await CreatePollManager.submit(e.target, btn);
            });

            document.getElementById('logout-btn').addEventListener('click', () => {
                AuthManager.handleLogout();
            });

            document.querySelectorAll('.modal-close, .modal').forEach(el => {
                el.addEventListener('click', (e) => {
                    if (e.target === el || el.classList.contains('modal-close')) {
                        const modal = el.closest('.modal');
                        if (modal) {
                            UIHelpers.closeModal(modal.id);
                        }
                    }
                });
            });
        },

        loadMyPolls: async function() {
            const container = document.getElementById('my-polls-list');
            if (!container) return;

            UIHelpers.renderLoading(container);

            try {
                const polls = await api.get('/api/polls/my/list');

                if (polls.length === 0) {
                    UIHelpers.renderEmptyState(
                        container,
                        '📝',
                        '您还没有创建投票',
                        '点击上方按钮创建您的第一个投票',
                        `<button class="btn btn-primary mt-4" onclick="document.querySelector('[data-page=\"create-poll\"]').click()">创建投票</button>`
                    );
                    return;
                }

                container.innerHTML = polls.map(poll => {
                    const now = new Date();
                    const actuallyActive = poll.is_active && 
                        (!poll.end_time || new Date(poll.end_time) > now);

                    return `
                        <div class="poll-item" data-poll-id="${poll.id}">
                            <div class="poll-item-header">
                                <div>
                                    <div class="poll-item-title">${PollManager.escapeHtml(poll.title)}</div>
                                    ${poll.description ? `<div class="text-secondary">${PollManager.escapeHtml(poll.description)}</div>` : ''}
                                </div>
                                <span class="badge ${actuallyActive ? 'badge-success' : 'badge-secondary'}">
                                    ${actuallyActive ? '进行中' : '已结束'}
                                </span>
                            </div>
                            <div class="poll-item-meta">
                                <span>🗳️ ${poll.total_votes} 票</span>
                                <span>📅 ${UIHelpers.formatDate(poll.created_at)}</span>
                            </div>
                        </div>
                    `;
                }).join('');

                container.querySelectorAll('.poll-item').forEach(item => {
                    item.addEventListener('click', () => {
                        const pollId = parseInt(item.dataset.pollId);
                        PollManager.goToPollDetail(pollId);
                    });
                });

            } catch (error) {
                UIHelpers.renderEmptyState(
                    container,
                    '😢',
                    '加载失败',
                    error.message
                );
            }
        }
    };

    window.openModal = UIHelpers.openModal.bind(UIHelpers);
    window.closeModal = UIHelpers.closeModal.bind(UIHelpers);
    window.switchAuthModal = UIHelpers.switchAuthModal.bind(UIHelpers);
    window.PollManager = PollManager;
    window.CreatePollManager = CreatePollManager;

    document.addEventListener('DOMContentLoaded', function() {
        NavManager.init();
        EventBindings.init();
        CreatePollManager.init();
        
        AuthManager.loadCurrentUser().then(() => {
            PollManager.loadPolls();
        });
    });

})();
