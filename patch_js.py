import os, re

with open('static/main.js', 'r', encoding='utf-8') as f:
    js = f.read()

# Update doRegister
reg_replace = """
    if(data.requires_verification) {
        window.currentUserId = data.user_id;
        document.getElementById("register-form").style.display = "none";
        document.getElementById("login-form").style.display = "none";
        document.getElementById("otp-form").style.display = "block";
        document.getElementById("otp-alert").className = "alert alert-success";
        document.getElementById("otp-alert").innerText = data.message || "OTP sent successfully.";
        document.getElementById("otp-alert").style.display = "block";
    } else if(data.registered){
"""
js = js.replace('if(data.registered){', reg_replace)

# Update doLogin
login_replace = """
    if(data.requires_verification) {
        window.currentUserId = data.user_id;
        document.getElementById("register-form").style.display = "none";
        document.getElementById("login-form").style.display = "none";
        document.getElementById("otp-form").style.display = "block";
        document.getElementById("otp-alert").className = "alert alert-error";
        document.getElementById("otp-alert").innerText = data.error || "Please verify your account.";
        document.getElementById("otp-alert").style.display = "block";
    } else if(data.user_id){
"""
js = js.replace('if(data.user_id){', login_replace)

# Ensure rg-phone is part of the doRegister payload
# Original: let pl={username:u,email:e,password:p,first_name:document.getElementById("rg-fn").value,last_name:document.getElementById("rg-ln").value,phone:document.getElementById("rg-phone")?document.getElementById("rg-phone").value:"",
js = js.replace(
    'phone:document.getElementById("rg-phone")?document.getElementById("rg-phone").value:""',
    'phone:document.getElementById("rg-phone").value'
)
# If the original JS didn't have phone, let's just use regex to insert it if missing.
# We will just pass it safely:
payload_match = re.search(r'let\s+pl\s*=\s*\{.*?\}', js)
if payload_match:
    payload_str = payload_match.group(0)
    if 'phone' not in payload_str:
        new_payload = payload_str.replace('}', ', phone:document.getElementById("rg-phone").value}')
        js = js.replace(payload_str, new_payload)

# Add authTab logic so otp form hides when switching tabs
js = js.replace('document.getElementById("register-form").style.display="none";', 'document.getElementById("register-form").style.display="none";\n    if(document.getElementById("otp-form")) document.getElementById("otp-form").style.display="none";')

new_funcs = """

async function verifyOTP(type) {
    if(!window.currentUserId) return;
    const inputId = type === 'email' ? 'otp-email-input' : 'otp-phone-input';
    const otpVal = document.getElementById(inputId).value.trim();
    if(!otpVal || otpVal.length < 6) {
        document.getElementById("otp-alert").className = "alert alert-error";
        document.getElementById("otp-alert").innerText = "Please enter the 6-digit OTP.";
        document.getElementById("otp-alert").style.display = "block";
        return;
    }
    try {
        const btn = document.getElementById(type === 'email' ? 'btn-verify-email' : 'btn-verify-phone');
        btn.innerText = "Verifying...";
        btn.disabled = true;
        
        let res = await fetch("/api/verify-otp", {
            method:"POST", headers:{"Content-Type":"application/json"},
            body:JSON.stringify({user_id: window.currentUserId, type: type, otp: otpVal})
        });
        let data = await res.json();
        
        btn.innerText = type === 'email' ? 'Verify Email' : 'Verify Phone';
        btn.disabled = false;
        
        if(data.error) {
            document.getElementById("otp-alert").className = "alert alert-error";
            document.getElementById("otp-alert").innerText = data.error;
            document.getElementById("otp-alert").style.display = "block";
        } else {
            document.getElementById("otp-alert").className = "alert alert-success";
            document.getElementById("otp-alert").innerText = data.message;
            document.getElementById("otp-alert").style.display = "block";
            
            if(data.activated) {
                setTimeout(() => {
                    document.getElementById("otp-form").style.display = "none";
                    document.getElementById("login-form").style.display = "block";
                    document.getElementById("main-success").innerText = "Account activated successfully! Please sign in.";
                    document.getElementById("main-success").style.display = "block";
                }, 2000);
            }
        }
    } catch(e) {
        console.error(e);
        document.getElementById("otp-alert").className = "alert alert-error";
        document.getElementById("otp-alert").innerText = "Network error. Try again.";
        document.getElementById("otp-alert").style.display = "block";
    }
}

async function resendOTP(type) {
    if(!window.currentUserId) return;
    try {
        let res = await fetch("/api/resend-otp", {
            method:"POST", headers:{"Content-Type":"application/json"},
            body:JSON.stringify({user_id: window.currentUserId, type: type})
        });
        let data = await res.json();
        if(data.error) {
            document.getElementById("otp-alert").className = "alert alert-error";
            document.getElementById("otp-alert").innerText = data.error;
        } else {
            document.getElementById("otp-alert").className = "alert alert-success";
            document.getElementById("otp-alert").innerText = "New OTP sent to your " + type + ".";
        }
        document.getElementById("otp-alert").style.display = "block";
    } catch(e) {
        console.error(e);
    }
}
"""

if "async function verifyOTP" not in js:
    js += new_funcs

with open('static/main.js', 'w', encoding='utf-8') as f:
    f.write(js)

print("JS patch applied successfully.")
