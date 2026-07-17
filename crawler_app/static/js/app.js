/**
 * E-commerce Review Crawler - Frontend JavaScript
 * Modern & Minimal UI interactions
 */

// ============== State ==============
const state = {
    activeWebSockets: new Map(),
    currentJobId: null,
};

// ============== DOM Ready ==============
document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    initForm();
    initStarsFilter();
    initWebSocketsForActiveJobs();
});

// ============== Tab Navigation ==============
function initTabs() {
    const tabs = document.querySelectorAll('.tab');

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const tabId = tab.dataset.tab;

            // Update active tab
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');

            // Show corresponding content
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            document.getElementById(`${tabId}-tab`)?.classList.add('active');
        });
    });
}

// ============== Stars Filter ==============
function initStarsFilter() {
    const allCheckbox = document.querySelector('input[name="stars"][value="all"]');
    const starCheckboxes = document.querySelectorAll('input[name="stars"]:not([value="all"])');
    const hint = document.getElementById('stars-hint');

    if (!allCheckbox) return;

    // "All" unchecks individual stars
    allCheckbox.addEventListener('change', () => {
        if (allCheckbox.checked) {
            starCheckboxes.forEach(cb => cb.checked = false);
        }
        updateStarsHint();
    });

    // Individual star unchecks "All"
    starCheckboxes.forEach(cb => {
        cb.addEventListener('change', () => {
            if (cb.checked) {
                allCheckbox.checked = false;
            }
            // If nothing selected, re-check "All"
            const anyChecked = Array.from(starCheckboxes).some(c => c.checked);
            if (!anyChecked) {
                allCheckbox.checked = true;
            }
            updateStarsHint();
        });
    });

    function updateStarsHint() {
        if (!hint) return;
        const filter = getStarsFilter();
        if (filter === 'all') {
            hint.textContent = 'Crawling all reviews regardless of rating';
        } else {
            const stars = filter.split(',');
            hint.textContent = `Crawling only ${stars.map(s => s + '-star').join(', ')} reviews`;
        }
    }
}

function getStarsFilter() {
    const allCheckbox = document.querySelector('input[name="stars"][value="all"]');
    if (allCheckbox && allCheckbox.checked) return 'all';

    const checked = document.querySelectorAll('input[name="stars"]:not([value="all"]):checked');
    if (checked.length === 0) return 'all';

    return Array.from(checked).map(cb => cb.value).sort().join(',');
}

// ============== Form Handling ==============
function initForm() {
    const form = document.getElementById('crawl-form');

    if (form) {
        form.addEventListener('submit', handleFormSubmit);
    }
}

async function handleFormSubmit(e) {
    e.preventDefault();

    const form = e.target;
    const formData = new FormData(form);

    // Get active tab (urls or keywords)
    const activeTab = document.querySelector('.tab.active')?.dataset.tab || 'urls';

    // Build request
    const request = {
        platform: formData.get('platform'),
        config: {
            max_reviews: parseInt(formData.get('max_reviews')) || 200,
            rate_limit_delay: parseFloat(formData.get('rate_limit_delay')) || 1.0,
            save_snapshots: formData.get('save_snapshots') === 'on',
            stars_filter: getStarsFilter(),
        }
    };

    // Add URLs or keywords based on active tab
    if (activeTab === 'urls') {
        const urlsText = formData.get('urls')?.trim();
        if (urlsText) {
            request.urls = urlsText.split('\n').filter(u => u.trim());
        }
    } else {
        const keywordsText = formData.get('keywords')?.trim();
        if (keywordsText) {
            request.keywords = keywordsText.split(',').map(k => k.trim()).filter(k => k);
        }
    }

    // Validate
    if (!request.urls?.length && !request.keywords?.length) {
        showToast('Please enter URLs or keywords', 'error');
        return;
    }

    try {
        const response = await fetch('/api/crawl/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(request),
        });

        const data = await response.json();

        if (response.ok) {
            showToast(`Crawl job started: #${data.job_id}`, 'success');
            form.reset();

            // Reload to show new job
            setTimeout(() => location.reload(), 500);
        } else {
            showToast(data.error || 'Failed to start crawl', 'error');
        }
    } catch (error) {
        showToast('Network error', 'error');
        console.error(error);
    }
}

// ============== Job Actions ==============
async function pauseJob(jobId) {
    try {
        const response = await fetch(`/api/crawl/${jobId}/pause`, { method: 'POST' });
        const data = await response.json();

        if (response.ok) {
            showToast('Job paused', 'success');
            updateJobStatus(jobId);
        } else {
            showToast(data.error || 'Failed to pause', 'error');
        }
    } catch (error) {
        showToast('Network error', 'error');
    }
}

async function resumeJob(jobId) {
    try {
        const response = await fetch(`/api/crawl/${jobId}/resume`, { method: 'POST' });
        const data = await response.json();

        if (response.ok) {
            showToast('Job resumed', 'success');
            updateJobStatus(jobId);
        } else {
            showToast(data.error || 'Failed to resume', 'error');
        }
    } catch (error) {
        showToast('Network error', 'error');
    }
}

async function stopJob(jobId) {
    if (!confirm('Are you sure you want to stop this job?')) return;

    try {
        const response = await fetch(`/api/crawl/${jobId}/stop`, { method: 'POST' });
        const data = await response.json();

        if (response.ok) {
            showToast('Job stopped', 'success');
            location.reload();
        } else {
            showToast(data.error || 'Failed to stop', 'error');
        }
    } catch (error) {
        showToast('Network error', 'error');
    }
}

async function deleteJob(jobId) {
    if (!confirm('Are you sure you want to delete this job?')) return;

    try {
        const response = await fetch(`/api/crawl/${jobId}`, { method: 'DELETE' });
        const data = await response.json();

        if (response.ok) {
            showToast('Job deleted', 'success');
            document.getElementById(`job-${jobId}`)?.remove();
            updateJobCount();
        } else {
            showToast(data.error || 'Failed to delete', 'error');
        }
    } catch (error) {
        showToast('Network error', 'error');
    }
}

async function previewJob(jobId) {
    try {
        const response = await fetch(`/api/crawl/${jobId}/preview?limit=20`);
        const data = await response.json();

        if (response.ok) {
            showPreviewModal(data);
        } else {
            showToast(data.error || 'Failed to load preview', 'error');
        }
    } catch (error) {
        showToast('Network error', 'error');
    }
}

// ============== Preview Modal ==============
function showPreviewModal(data) {
    const modal = document.getElementById('preview-modal');
    const content = document.getElementById('preview-content');

    if (!data.reviews?.length) {
        content.innerHTML = '<p class="empty-state">No reviews to preview</p>';
    } else {
        content.innerHTML = `
            <p style="margin-bottom: 16px; color: var(--color-text-secondary)">
                Showing ${data.reviews.length} of ${data.total} reviews
            </p>
            <table class="preview-table">
                <thead>
                    <tr>
                        <th>Rating</th>
                        <th>Review</th>
                        <th>Product</th>
                    </tr>
                </thead>
                <tbody>
                    ${data.reviews.map(r => `
                        <tr>
                            <td class="rating-stars">${'★'.repeat(r.rating)}${'☆'.repeat(5 - r.rating)}</td>
                            <td class="review-text" title="${escapeHtml(r.review_content)}">${escapeHtml(r.review_content)}</td>
                            <td>${escapeHtml(r.product_name || '-')}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    }

    modal.classList.add('open');
}

function closeModal() {
    document.getElementById('preview-modal')?.classList.remove('open');
}

// Close modal on backdrop click
document.addEventListener('click', (e) => {
    if (e.target.classList.contains('modal-backdrop')) {
        closeModal();
    }
});

// Close modal on Escape key
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeModal();
    }
});

// ============== WebSocket ==============
function initWebSocketsForActiveJobs() {
    const jobCards = document.querySelectorAll('.job-card.running, .job-card.paused');

    jobCards.forEach(card => {
        const jobId = card.dataset.jobId;
        if (jobId) {
            connectWebSocket(jobId);
        }
    });
}

function connectWebSocket(jobId) {
    if (state.activeWebSockets.has(jobId)) return;

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(`${protocol}//${window.location.host}/ws/${jobId}`);

    ws.onopen = () => {
        console.log(`WebSocket connected for job ${jobId}`);
        state.activeWebSockets.set(jobId, ws);
    };

    ws.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            handleWebSocketMessage(jobId, data);
        } catch (e) {
            console.error('Failed to parse WebSocket message', e);
        }
    };

    ws.onclose = () => {
        console.log(`WebSocket closed for job ${jobId}`);
        state.activeWebSockets.delete(jobId);
    };

    ws.onerror = (error) => {
        console.error(`WebSocket error for job ${jobId}`, error);
    };
}

function handleWebSocketMessage(jobId, data) {
    const card = document.getElementById(`job-${jobId}`);
    if (!card) return;

    switch (data.type) {
        case 'progress':
            updateJobCard(card, data.data);
            break;

        case 'review_count':
            updateReviewCount(jobId, data.count);
            break;

        case 'completed':
            showToast(`Job #${jobId} completed! ${data.total_reviews} reviews crawled.`, 'success');
            location.reload();
            break;

        case 'error':
            showToast(`Job #${jobId} error: ${data.error}`, 'error');
            location.reload();
            break;

        case 'ping':
            // Respond to keep connection alive
            break;
    }
}

function updateJobCard(card, progress) {
    // Update progress bar
    const progressFill = card.querySelector('.progress-fill');
    if (progressFill) {
        progressFill.style.width = `${progress.progress_percent || 0}%`;
    }

    // Update progress text
    const progressText = card.querySelector('.progress-text');
    if (progressText) {
        progressText.textContent = `${progress.processed_products || 0}/${progress.total_products || 0} products`;
    }

    // Update review count
    const reviewCount = card.querySelector('.stat-value');
    if (reviewCount) {
        reviewCount.textContent = progress.total_reviews || 0;
    }

    // Update message
    if (progress.message) {
        let messageEl = card.querySelector('.job-message');
        if (!messageEl) {
            messageEl = document.createElement('p');
            messageEl.className = 'job-message';
            const actions = card.querySelector('.job-actions');
            actions?.parentNode.insertBefore(messageEl, actions);
        }
        messageEl.textContent = progress.message;
    }
}

function updateReviewCount(jobId, count) {
    const el = document.getElementById(`reviews-${jobId}`);
    if (el) {
        el.textContent = count;
    }
}

async function updateJobStatus(jobId) {
    try {
        const response = await fetch(`/api/crawl/${jobId}/status`);
        const data = await response.json();

        if (response.ok) {
            const card = document.getElementById(`job-${jobId}`);
            if (card) {
                // Update status badge
                const badge = card.querySelector('.status-badge');
                if (badge) {
                    badge.className = `status-badge ${data.status}`;
                    badge.innerHTML = data.status === 'running'
                        ? '<span class="status-dot pulse"></span>' + data.status
                        : data.status;
                }

                // Update card class
                card.className = `job-card ${data.status}`;
            }
        }
    } catch (error) {
        console.error('Failed to update job status', error);
    }
}

function updateJobCount() {
    const count = document.querySelectorAll('.job-card').length;
    const countEl = document.getElementById('job-count');
    if (countEl) {
        countEl.textContent = `${count} jobs`;
    }
}

// ============== Toast Notifications ==============
function showToast(message, type = 'info') {
    let container = document.querySelector('.toast-container');

    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;

    container.appendChild(toast);

    // Auto-remove after 4 seconds
    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// ============== Utilities ==============
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
