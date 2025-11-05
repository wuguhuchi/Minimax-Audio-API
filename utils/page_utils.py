"""页面检查工具 - JavaScript 代码片段"""

# 检查剩余点数的 JavaScript 代码
CHECK_CREDITS_SCRIPT = """
    () => {
        // 方法1: 查找包含 "Upgrade" 文本的按钮，然后在其父容器中查找点数
        const upgradeButton = Array.from(document.querySelectorAll('button'))
            .find(btn => btn.textContent && btn.textContent.includes('Upgrade'));
        
        if (upgradeButton) {
            const parent = upgradeButton.parentElement;
            if (parent) {
                const firstButton = parent.querySelector('button:first-child');
                if (firstButton) {
                    const spans = firstButton.querySelectorAll('span');
                    for (const span of spans) {
                        const text = span.textContent.trim();
                        const cleaned = text.replace(/,/g, '').replace(/\\s/g, '');
                        if (/^\\d+$/.test(cleaned) && cleaned.length >= 2) {
                            return text;
                        }
                    }
                }
            }
        }
        
        // 方法2: 直接查找所有包含数字的 text-brand_00 或 font-[600] span
        // 使用 querySelectorAll 时，方括号需要转义，但这里使用更安全的方法
        const allSpans = Array.from(document.querySelectorAll('span.text-brand_00'));
        // 也查找 class 包含 font-[600] 的 span（使用属性选择器）
        const font600Spans = Array.from(document.querySelectorAll('span[class*="font-"]'));
        const combinedSpans = [...allSpans, ...font600Spans];
        
        for (const span of combinedSpans) {
            const text = span.textContent.trim();
            const cleaned = text.replace(/,/g, '').replace(/\\s/g, '');
            if (/^\\d+$/.test(cleaned) && cleaned.length >= 2) {
                return text;
            }
        }
        
        return null;
    }
"""

# 检查登录状态的 JavaScript 代码
CHECK_LOGIN_STATUS_SCRIPT = """
    () => {
        const userComponent = document.querySelector('#video-user-component');
        if (!userComponent) {
            return { is_logged_in: false, reason: 'user_component_not_found' };
        }
        
        const avatarImg = userComponent.querySelector('img[alt*="avatar"]');
        if (avatarImg) {
            return { is_logged_in: true, reason: 'avatar_found' };
        }
        
        const signInText = userComponent.textContent || '';
        if (signInText.includes('Sign In') || signInText.includes('登录')) {
            return { is_logged_in: false, reason: 'sign_in_button_found' };
        }
        
        return { is_logged_in: false, reason: 'unknown_state' };
    }
"""

