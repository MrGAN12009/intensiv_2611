// Основной JavaScript файл

// Мобильное меню
document.addEventListener('DOMContentLoaded', function() {
    const navToggle = document.querySelector('.nav-toggle');
    const navMenu = document.querySelector('.nav-menu');
    
    if (navToggle) {
        navToggle.addEventListener('click', function() {
            navMenu.classList.toggle('active');
        });
    }
    
    // Закрытие меню при клике вне его
    document.addEventListener('click', function(event) {
        if (!event.target.closest('.navbar')) {
            navMenu.classList.remove('active');
        }
    });
});

// Утилиты для показа уведомлений
function showNotification(message, type = 'info') {
    // Можно интегрировать библиотеку для toast уведомлений
    console.log(`[${type}] ${message}`);
}

// Автоматическое скрытие flash сообщений
setTimeout(function() {
    const flashMessages = document.querySelectorAll('.alert');
    flashMessages.forEach(function(msg) {
        msg.style.transition = 'opacity 0.5s';
        msg.style.opacity = '0';
        setTimeout(function() {
            msg.remove();
        }, 500);
    });
}, 5000);

