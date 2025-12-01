// Telegram Mini App для просмотра непроанализированных сообщений

// Инициализация Telegram WebApp
const tg = window.Telegram.WebApp;
tg.ready();
tg.expand();

// Состояние приложения
let currentOffset = 0;
const limit = 20;
let totalMessages = 0;
let loadedMessages = [];

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', function() {
    loadStats();
    loadMessages();
    
    // Обработчики кнопок
    document.getElementById('refreshBtn').addEventListener('click', function() {
        currentOffset = 0;
        loadedMessages = [];
        loadMessages();
    });
    
    document.getElementById('markAllBtn').addEventListener('click', function() {
        markAllAsAnalyzed();
    });
    
    document.getElementById('loadMoreBtn').addEventListener('click', function() {
        loadMoreMessages();
    });
    
    // Настройка темы Telegram
    if (tg.colorScheme === 'dark') {
        document.body.style.backgroundColor = '#212121';
    }
});

// Загрузка статистики
async function loadStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();
        
        if (data.success) {
            document.getElementById('totalCount').textContent = data.stats.total;
            document.getElementById('unanalyzedCount').textContent = data.stats.unanalyzed;
            totalMessages = data.stats.unanalyzed;
        }
    } catch (error) {
        console.error('Ошибка при загрузке статистики:', error);
    }
}

// Загрузка сообщений
async function loadMessages() {
    const loadingEl = document.getElementById('loading');
    const messagesList = document.getElementById('messagesList');
    const emptyState = document.getElementById('emptyState');
    const loadMore = document.getElementById('loadMore');
    
    loadingEl.style.display = 'block';
    messagesList.innerHTML = '';
    emptyState.style.display = 'none';
    loadMore.style.display = 'none';
    
    try {
        const response = await fetch(`/api/messages/unanalyzed?limit=${limit}&offset=${currentOffset}`);
        const data = await response.json();
        
        if (data.success) {
            if (data.messages.length === 0) {
                if (currentOffset === 0) {
                    emptyState.style.display = 'block';
                    messagesList.innerHTML = '';
                }
            } else {
                loadedMessages = [...loadedMessages, ...data.messages];
                renderMessages(data.messages);
                
                // Показываем кнопку "Загрузить еще", если есть еще сообщения
                if (currentOffset + data.messages.length < data.total) {
                    loadMore.style.display = 'block';
                }
            }
            
            // Обновляем статистику
            loadStats();
        } else {
            showError('Ошибка при загрузке сообщений: ' + data.error);
        }
    } catch (error) {
        console.error('Ошибка при загрузке сообщений:', error);
        showError('Ошибка при загрузке сообщений');
    } finally {
        loadingEl.style.display = 'none';
    }
}

// Загрузка дополнительных сообщений
function loadMoreMessages() {
    currentOffset += limit;
    loadMessages();
}

// Отображение сообщений
function renderMessages(messages) {
    const messagesList = document.getElementById('messagesList');
    
    messages.forEach(message => {
        const messageCard = createMessageCard(message);
        messagesList.appendChild(messageCard);
    });
}

// Создание карточки сообщения
function createMessageCard(message) {
    const card = document.createElement('div');
    card.className = 'message-card';
    card.dataset.messageId = message.id;
    
    const date = new Date(message.date);
    const formattedDate = date.toLocaleString('ru-RU', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
    
    card.innerHTML = `
        <div class="message-header">
            <div class="message-sender">${escapeHtml(message.sender || 'Неизвестный')}</div>
            <div class="message-date">${formattedDate}</div>
        </div>
        <div class="message-text">${escapeHtml(message.text || '[Пустое сообщение]')}</div>
        <div class="message-meta">Chat ID: ${message.chat_id} | Message ID: ${message.id}</div>
        <div class="message-actions">
            <button class="message-action-btn btn-mark" onclick="markAsAnalyzed(${message.id}, this)">
                ✅ Отметить как проанализированное
            </button>
        </div>
    `;
    
    return card;
}

// Отметить сообщение как проанализированное
async function markAsAnalyzed(messageId, button) {
    button.disabled = true;
    button.textContent = '⏳ Обработка...';
    
    try {
        const response = await fetch(`/api/messages/${messageId}/mark-analyzed`, {
            method: 'POST'
        });
        
        const data = await response.json();
        
        if (data.success) {
            // Удаляем карточку сообщения
            const card = document.querySelector(`[data-message-id="${messageId}"]`);
            if (card) {
                card.style.opacity = '0';
                card.style.transition = 'opacity 0.3s';
                setTimeout(() => {
                    card.remove();
                    // Обновляем статистику
                    loadStats();
                    // Проверяем, нужно ли скрыть список
                    const remainingMessages = document.querySelectorAll('.message-card').length;
                    if (remainingMessages === 0) {
                        document.getElementById('emptyState').style.display = 'block';
                    }
                }, 300);
            }
            
            // Показываем уведомление
            tg.showAlert('Сообщение отмечено как проанализированное');
        } else {
            showError('Ошибка: ' + data.error);
            button.disabled = false;
            button.textContent = '✅ Отметить как проанализированное';
        }
    } catch (error) {
        console.error('Ошибка при отметке сообщения:', error);
        showError('Ошибка при отметке сообщения');
        button.disabled = false;
        button.textContent = '✅ Отметить как проанализированное';
    }
}

// Отметить все сообщения как проанализированные
async function markAllAsAnalyzed() {
    const cards = document.querySelectorAll('.message-card');
    if (cards.length === 0) {
        tg.showAlert('Нет сообщений для отметки');
        return;
    }
    
    if (!confirm(`Отметить все ${cards.length} сообщений как проанализированные?`)) {
        return;
    }
    
    const button = document.getElementById('markAllBtn');
    button.disabled = true;
    button.textContent = '⏳ Обработка...';
    
    let successCount = 0;
    let failCount = 0;
    
    for (const card of cards) {
        const messageId = parseInt(card.dataset.messageId);
        try {
            const response = await fetch(`/api/messages/${messageId}/mark-analyzed`, {
                method: 'POST'
            });
            const data = await response.json();
            
            if (data.success) {
                successCount++;
                card.style.opacity = '0';
                setTimeout(() => card.remove(), 100);
            } else {
                failCount++;
            }
        } catch (error) {
            failCount++;
            console.error(`Ошибка при отметке сообщения ${messageId}:`, error);
        }
    }
    
    button.disabled = false;
    button.textContent = '✅ Отметить все как проанализированные';
    
    // Обновляем статистику
    loadStats();
    
    // Показываем результат
    if (failCount === 0) {
        tg.showAlert(`Все ${successCount} сообщений отмечены как проанализированные`);
        document.getElementById('emptyState').style.display = 'block';
    } else {
        tg.showAlert(`Отмечено: ${successCount}, Ошибок: ${failCount}`);
    }
}

// Экранирование HTML
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Показ ошибки
function showError(message) {
    tg.showAlert(message);
    console.error(message);
}

