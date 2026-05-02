let currentUser = null;
let currentPollId = null;

function showToast(message, type = 'success') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    
    setTimeout(() => {
        toast.remove();
    }, 3000);
}

function showPage(pageId) {
    document.querySelectorAll('.page').forEach(page => {
        page.classList.remove('active');
    });
    document.getElementById(pageId).classList.add('active');
}

function formatDate(dateStr) {
    if (!dateStr) return '-';
    const date = new Date(dateStr);
    return date.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function getVoteTypeLabel(type) {
    return type === 'single' ? '单选' : `多选(最多${type.max_choices || 2}项)`;
}

function getResultVisibilityLabel(visibility) {
    const labels = {
        'public': '公开',
        'private': '私有',
        'after_vote': '投票后可见'
    };
    return labels[visibility] || visibility;
}

function updateNav() {
    const navLinks = document.querySelectorAll('.navbar-links a[data-page]');
    const authLinks = document.getElementById('auth-links');
    const userLinks = document.getElementById('user-links');
    
    navLinks.forEach(link => {
        if (link.dataset.page === 'home') {
            link.style.display = 'inline-block';
        } else if (['create-poll', 'my-polls'].includes(link.dataset.page)) {
            link.style.display = api.isLoggedIn() ? 'inline-block' : 'none';
        }
    });
    
    if (api.isLoggedIn()) {
        authLinks.style.display = 'none';
        userLinks.style.display = 'flex';
        if (currentUser) {
            document.getElementById('user-avatar').textContent = currentUser.username[0].toUpperCase();
        }
    } else {
        authLinks.style.display = 'flex';
        userLinks.style.display = 'none';
    }
}

async function loadCurrentUser() {
    if (api.isLoggedIn()) {
        try {
            currentUser = await api.get('/api/auth/me');
            updateNav();
        } catch (error) {
            api.clearToken();
            updateNav();
        }
    }
}

function openModal(modalId) {
    document.getElementById(modalId).classList.add('active');
}

function closeModal(modalId) {
    document.getElementById(modalId).classList.remove('active');
}

async function handleLogin(e) {
    e.preventDefault();
    const form = e.target;
    const btn = form.querySelector('button[type="submit"]');
    const originalText = btn.innerHTML;
    
    btn.innerHTML = '<span class="loading"></span>';
    btn.disabled = true;
    
    try {
        const data = await api.post('/api/auth/login', {
            username: form.username.value,
            password: form.password.value
        });
        
        api.setToken(data.access_token);
        currentUser = data.user;
        
        closeModal('login-modal');
        form.reset();
        updateNav();
        showToast('登录成功！');
        
        if (currentPage === 'poll-detail' && currentPollId) {
            loadPollDetail(currentPollId);
        }
    } catch (error) {
        showToast(error.message, 'error');
    } finally {
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
}

async function handleRegister(e) {
    e.preventDefault();
    const form = e.target;
    const btn = form.querySelector('button[type="submit"]');
    const originalText = btn.innerHTML;
    
    btn.innerHTML = '<span class="loading"></span>';
    btn.disabled = true;
    
    if (form.password.value !== form.confirm_password.value) {
        showToast('两次输入的密码不一致', 'error');
        btn.innerHTML = originalText;
        btn.disabled = false;
        return;
    }
    
    try {
        const data = await api.post('/api/auth/register', {
            username: form.username.value,
            email: form.email.value || undefined,
            password: form.password.value
        });
        
        api.setToken(data.access_token);
        currentUser = data.user;
        
        closeModal('register-modal');
        form.reset();
        updateNav();
        showToast('注册成功！');
    } catch (error) {
        showToast(error.message, 'error');
    } finally {
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
}

function handleLogout() {
    api.clearToken();
    currentUser = null;
    updateNav();
    showPage('home');
    loadPolls();
    showToast('已退出登录');
}

async function loadPolls() {
    const container = document.getElementById('polls-list');
    container.innerHTML = '<div style="text-align: center; padding: 40px;"><span class="loading"></span> 加载中...</div>';
    
    try {
        const polls = await api.get('/api/polls?is_active=true');
        
        if (polls.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <div class="empty-state-icon">📋</div>
                    <div class="empty-state-title">暂无投票</div>
                    <div class="empty-state-text">快来创建第一个投票吧！</div>
                </div>
            `;
            return;
        }
        
        container.innerHTML = polls.map(poll => `
            <div class="poll-item" onclick="goToPollDetail(${poll.id})">
                <div class="poll-item-header">
                    <div>
                        <div class="poll-item-title">${poll.title}</div>
                        ${poll.description ? `<div style="color: var(--text-secondary); font-size: 0.875rem;">${poll.description}</div>` : ''}
                    </div>
                    <span class="badge ${poll.is_active ? 'badge-success' : 'badge-secondary'}">
                        ${poll.is_active ? '进行中' : '已结束'}
                    </span>
                </div>
                <div class="poll-item-meta">
                    <span>
                        <span class="badge ${poll.vote_type === 'single' ? 'badge-info' : 'badge-warning'}">
                            ${poll.vote_type === 'single' ? '单选' : '多选'}
                        </span>
                    </span>
                    <span>🗳️ ${poll.total_votes} 票</span>
                    <span>📅 ${formatDate(poll.created_at)}</span>
                    ${poll.end_time ? `<span>⏰ 截止: ${formatDate(poll.end_time)}</span>` : ''}
                </div>
            </div>
        `).join('');
    } catch (error) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-state-icon">😢</div>
                <div class="empty-state-title">加载失败</div>
                <div class="empty-state-text">${error.message}</div>
                <button class="btn btn-primary" style="margin-top: 20px;" onclick="loadPolls()">重试</button>
            </div>
        `;
    }
}

function goToPollDetail(pollId) {
    currentPollId = pollId;
    currentPage = 'poll-detail';
    showPage('poll-detail');
    loadPollDetail(pollId);
}

async function loadPollDetail(pollId) {
    const container = document.getElementById('poll-detail-content');
    container.innerHTML = '<div style="text-align: center; padding: 40px;"><span class="loading"></span> 加载中...</div>';
    
    try {
        const [poll, voteStatus] = await Promise.all([
            api.get(`/api/polls/${pollId}`),
            api.get(`/api/vote/${pollId}/check`).catch(() => ({ has_voted: false }))
        ]);
        
        currentPollData = poll;
        currentHasVoted = voteStatus.has_voted;
        
        const isCreator = currentUser && currentUser.id === poll.created_by;
        const canEdit = isCreator || (currentUser && currentUser.role === 'admin');
        const canVote = poll.is_active && !voteStatus.has_voted;
        const isSingle = poll.vote_type === 'single';
        
        const now = new Date();
        const hasEndTime = poll.end_time && new Date(poll.end_time) < now;
        const actuallyActive = poll.is_active && !hasEndTime;
        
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
                resultHtml = renderResults(results);
            } catch (e) {
                if (e.status !== 403) {
                    console.error(e);
                }
            }
        }
        
        container.innerHTML = `
            <div class="card">
                <div class="poll-detail-header">
                    <div class="poll-detail-info">
                        <h1 class="poll-detail-title">${poll.title}</h1>
                        ${poll.description ? `<p class="poll-detail-description">${poll.description}</p>` : ''}
                        <div class="poll-detail-meta">
                            <span class="badge ${actuallyActive ? 'badge-success' : 'badge-secondary'}">
                                ${actuallyActive ? '进行中' : '已结束'}
                            </span>
                            <span class="badge ${isSingle ? 'badge-info' : 'badge-warning'}">
                                ${isSingle ? '单选' : `多选(最多${poll.max_choices}项)`}
                            </span>
                            <span class="badge badge-info">
                                结果: ${getResultVisibilityLabel(poll.result_visibility)}
                            </span>
                            <span>🗳️ ${poll.total_votes} 票</span>
                            ${poll.end_time ? `<span>⏰ 截止: ${formatDate(poll.end_time)}</span>` : ''}
                        </div>
                    </div>
                    <div class="poll-detail-actions">
                        <button class="btn btn-secondary" onclick="showPage('home'); loadPolls();">返回</button>
                        ${canEdit ? `<button class="btn btn-primary" onclick="editPoll(${pollId})">编辑</button>` : ''}
                        ${canEdit ? `<button class="btn btn-danger" onclick="confirmDeletePoll(${pollId})">删除</button>` : ''}
                    </div>
                </div>
            </div>
            
            ${voteStatus.has_voted ? `
                <div class="card" style="background-color: #d1fae5; border: 1px solid #10b981;">
                    <div style="color: #065f46; font-weight: 500;">
                        ✅ 您已完成投票
                    </div>
                </div>
            ` : ''}
            
            ${actuallyActive && !voteStatus.has_voted ? `
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">请选择${isSingle ? '' : `（最多${poll.max_choices}项）`}</div>
                    </div>
                    <div class="options-list" id="vote-options">
                        ${poll.options.map((opt, idx) => `
                            <div class="option-item" data-option-id="${opt.id}" onclick="toggleOption(this, ${isSingle}, ${poll.max_choices})">
                                <div class="${isSingle ? 'option-radio' : 'option-checkbox'}">
                                    ${isSingle ? '<span class="radio-symbol"></span>' : '<span class="checkbox-symbol"></span>'}
                                </div>
                                <div class="option-text">${opt.text}</div>
                            </div>
                        `).join('')}
                    </div>
                    <button class="btn btn-primary" style="margin-top: 20px; width: 100%;" onclick="submitVote(${pollId})" id="submit-vote-btn">
                        提交投票
                    </button>
                </div>
            ` : ''}
            
            ${resultHtml || ''}
        `;
    } catch (error) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-state-icon">😢</div>
                <div class="empty-state-title">加载失败</div>
                <div class="empty-state-text">${error.message}</div>
                <button class="btn btn-primary" style="margin-top: 20px;" onclick="showPage('home'); loadPolls();">返回列表</button>
            </div>
        `;
    }
}

function toggleOption(element, isSingle, maxChoices) {
    const optionsContainer = document.getElementById('vote-options');
    const allOptions = optionsContainer.querySelectorAll('.option-item');
    
    if (isSingle) {
        allOptions.forEach(opt => opt.classList.remove('selected'));
        element.classList.add('selected');
    } else {
        const selectedCount = optionsContainer.querySelectorAll('.option-item.selected').length;
        
        if (element.classList.contains('selected')) {
            element.classList.remove('selected');
        } else if (selectedCount < maxChoices) {
            element.classList.add('selected');
        } else {
            showToast(`最多只能选择 ${maxChoices} 项`, 'warning');
        }
    }
}

async function submitVote(pollId) {
    const selectedOptions = document.querySelectorAll('.option-item.selected');
    
    if (selectedOptions.length === 0) {
        showToast('请至少选择一个选项', 'warning');
        return;
    }
    
    const optionIds = Array.from(selectedOptions).map(el => parseInt(el.dataset.optionId));
    const btn = document.getElementById('submit-vote-btn');
    const originalText = btn.innerHTML;
    
    btn.innerHTML = '<span class="loading"></span>';
    btn.disabled = true;
    
    try {
        await api.post(`/api/vote/${pollId}`, { option_ids: optionIds });
        showToast('投票成功！');
        loadPollDetail(pollId);
    } catch (error) {
        showToast(error.message, 'error');
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
}

function renderResults(results) {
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
                                <span style="font-weight: 500;">${opt.text}</span>
                                <span class="result-stats">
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
}

function initCreatePoll() {
    const optionsContainer = document.getElementById('create-options');
    let optionCount = 2;
    
    optionsContainer.innerHTML = `
        <div class="option-input-group">
            <input type="text" class="form-input" placeholder="选项 1" required>
        </div>
        <div class="option-input-group">
            <input type="text" class="form-input" placeholder="选项 2" required>
        </div>
    `;
    
    document.getElementById('vote-type').addEventListener('change', function() {
        const maxChoicesGroup = document.getElementById('max-choices-group');
        if (this.value === 'multiple') {
            maxChoicesGroup.style.display = 'block';
        } else {
            maxChoicesGroup.style.display = 'none';
        }
    });
    
    document.getElementById('add-option-btn').onclick = function() {
        optionCount++;
        const newGroup = document.createElement('div');
        newGroup.className = 'option-input-group';
        newGroup.innerHTML = `
            <input type="text" class="form-input" placeholder="选项 ${optionCount}" required>
            <button type="button" class="btn btn-danger" onclick="this.parentElement.remove()">×</button>
        `;
        optionsContainer.insertBefore(newGroup, this);
    };
}

async function handleCreatePoll(e) {
    e.preventDefault();
    const form = e.target;
    const btn = form.querySelector('button[type="submit"]');
    const originalText = btn.innerHTML;
    
    btn.innerHTML = '<span class="loading"></span>';
    btn.disabled = true;
    
    try {
        const optionInputs = form.querySelectorAll('#create-options .option-input-group input[type="text"]');
        const options = Array.from(optionInputs)
            .map(input => input.value.trim())
            .filter(text => text.length > 0);
        
        if (options.length < 2) {
            throw new Error('至少需要2个选项');
        }
        
        const voteType = form.vote_type.value;
        const endTime = form.end_time.value ? new Date(form.end_time.value).toISOString() : null;
        
        const data = {
            title: form.title.value,
            description: form.description.value || undefined,
            vote_type: voteType,
            max_choices: voteType === 'multiple' ? parseInt(form.max_choices.value) : 1,
            is_anonymous: form.is_anonymous.checked,
            allow_guest: form.allow_guest.checked,
            result_visibility: form.result_visibility.value,
            end_time: endTime,
            options: options.map(text => ({ text }))
        };
        
        const poll = await api.post('/api/polls', data);
        showToast('投票创建成功！');
        form.reset();
        initCreatePoll();
        goToPollDetail(poll.id);
    } catch (error) {
        showToast(error.message, 'error');
    } finally {
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
}

async function loadMyPolls() {
    const container = document.getElementById('my-polls-list');
    container.innerHTML = '<div style="text-align: center; padding: 40px;"><span class="loading"></span> 加载中...</div>';
    
    try {
        const polls = await api.get('/api/polls/my/list');
        
        if (polls.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <div class="empty-state-icon">📝</div>
                    <div class="empty-state-title">您还没有创建投票</div>
                    <div class="empty-state-text">点击上方按钮创建您的第一个投票</div>
                    <button class="btn btn-primary" style="margin-top: 20px;" onclick="showPage('create-poll'); initCreatePoll();">创建投票</button>
                </div>
            `;
            return;
        }
        
        container.innerHTML = polls.map(poll => `
            <div class="poll-item" onclick="goToPollDetail(${poll.id})">
                <div class="poll-item-header">
                    <div>
                        <div class="poll-item-title">${poll.title}</div>
                        ${poll.description ? `<div style="color: var(--text-secondary); font-size: 0.875rem;">${poll.description}</div>` : ''}
                    </div>
                    <span class="badge ${poll.is_active ? 'badge-success' : 'badge-secondary'}">
                        ${poll.is_active ? '进行中' : '已结束'}
                    </span>
                </div>
                <div class="poll-item-meta">
                    <span>🗳️ ${poll.total_votes} 票</span>
                    <span>📅 ${formatDate(poll.created_at)}</span>
                </div>
            </div>
        `).join('');
    } catch (error) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-state-icon">😢</div>
                <div class="empty-state-title">加载失败</div>
                <div class="empty-state-text">${error.message}</div>
            </div>
        `;
    }
}

async function confirmDeletePoll(pollId) {
    if (confirm('确定要删除这个投票吗？此操作不可恢复。')) {
        try {
            await api.delete(`/api/polls/${pollId}`);
            showToast('投票已删除');
            showPage('home');
            loadPolls();
        } catch (error) {
            showToast(error.message, 'error');
        }
    }
}

function editPoll(pollId) {
    showToast('编辑功能开发中', 'warning');
}

document.addEventListener('DOMContentLoaded', function() {
    document.querySelectorAll('.navbar-brand, .navbar-links a[data-page]').forEach(el => {
        el.addEventListener('click', function(e) {
            e.preventDefault();
            const pageId = this.dataset.page || 'home';
            currentPage = pageId;
            showPage(pageId);
            
            if (pageId === 'home') {
                loadPolls();
            } else if (pageId === 'create-poll') {
                initCreatePoll();
            } else if (pageId === 'my-polls') {
                loadMyPolls();
            }
        });
    });
    
    document.getElementById('login-form').addEventListener('submit', handleLogin);
    document.getElementById('register-form').addEventListener('submit', handleRegister);
    document.getElementById('create-poll-form').addEventListener('submit', handleCreatePoll);
    document.getElementById('logout-btn').addEventListener('click', handleLogout);
    
    document.querySelectorAll('.modal-close, .modal').forEach(el => {
        el.addEventListener('click', function(e) {
            if (e.target === this || this.classList.contains('modal-close')) {
                this.closest('.modal').classList.remove('active');
            }
        });
    });
    
    loadCurrentUser();
    loadPolls();
});
