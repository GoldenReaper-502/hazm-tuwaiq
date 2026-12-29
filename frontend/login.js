
        const API_BASE = window.location.origin;

        // Show error message
        function showError(message) {
            const errorEl = document.getElementById('errorMessage');
            errorEl.textContent = message;
            errorEl.classList.add('show');
            setTimeout(() => errorEl.classList.remove('show'), 5000);
        }

        // Show success message
        function showSuccess(message) {
            const successEl = document.getElementById('successMessage');
            successEl.textContent = message;
            successEl.classList.add('show');
        }

        // Handle login form submission
        document.getElementById('loginForm').addEventListener('submit', async (e) => {
            e.preventDefault();

            const username = document.getElementById('username').value.trim();
            const password = document.getElementById('password').value;
            const button = document.getElementById('loginButton');

            if (!username || !password) {
                showError('الرجاء إدخال اسم المستخدم وكلمة المرور');
                return;
            }

            // Disable button and show loading
            button.disabled = true;
            button.innerHTML = '<span class="loading-spinner"></span>جاري تسجيل الدخول...';

            try {
                const response = await fetch(`${API_BASE}/api/auth/login`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ username, password }),
                });

                const data = await response.json();

                if (data.success && data.token) {
                    // Store token
                    localStorage.setItem('hazm_token', data.token);
                    localStorage.setItem('hazm_user', JSON.stringify(data.user));

                    // Show success and redirect
                    showSuccess(`${data.message} - جاري التوجيه...`);
                    
                    setTimeout(() => {
                        window.location.href = '/dashboard.html';
                    }, 1000);
                } else {
                    showError(data.message || 'فشل تسجيل الدخول');
                    button.disabled = false;
                    button.innerHTML = 'تسجيل الدخول';
                }
            } catch (error) {
                console.error('Login error:', error);
                showError('حدث خطأ أثناء الاتصال بالخادم');
                button.disabled = false;
                button.innerHTML = 'تسجيل الدخول';
            }
        });

        // Check if already logged in
        window.addEventListener('DOMContentLoaded', () => {
            const token = localStorage.getItem('hazm_token');
            if (token) {
                // Verify token is still valid
                fetch(`${API_BASE}/api/auth/me`, {
                    headers: {
                        'Authorization': `Bearer ${token}`
                    }
                }).then(response => {
                    if (response.ok) {
                        window.location.href = '/dashboard.html';
                    } else {
                        localStorage.removeItem('hazm_token');
                        localStorage.removeItem('hazm_user');
                    }
                }).catch(() => {
                    localStorage.removeItem('hazm_token');
                    localStorage.removeItem('hazm_user');
                });
            }
        });
    