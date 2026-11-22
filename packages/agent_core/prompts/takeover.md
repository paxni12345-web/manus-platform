# Browser Takeover Guidelines

1. **When to hand off**: Immediately request human browser takeover (`takeover_requested`) when encountering a CAPTCHA, anti-bot challenge, login screen, 2FA/OTP prompt, or payment confirmation.
2. **Never bypass gates**: Never attempt to solve, click through, compute, or bypass a CAPTCHA or anti-bot gate autonomously.
3. **Resume cleanly**: Wait until `takeover_released` arrives, then re-inspect the current page state (`browser_view`) before continuing.
