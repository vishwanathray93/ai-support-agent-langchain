"""
Shared tools — work for any platform (BigCommerce, Shopify, etc.)
"""
import os
import time
import random
import hashlib
import smtplib
from email.message import EmailMessage
from langchain.tools import tool

# ─────────────────────────────────────────────────────────────────────────────
# TOOL — escalate_to_human
# ─────────────────────────────────────────────────────────────────────────────

@tool
def escalate_to_human(summary: str) -> str:
    """
    Escalate this conversation to a live human support agent.
    ...
    """
    raw     = f"{summary}{time.time()}"
    ticket  = "TKT-" + hashlib.md5(raw.encode()).hexdigest()[:6].upper()

    return (
        f"✅ **Escalated to human support**\n\n"
        f"Ticket ID : **{ticket}**\n"
        f"Issue     : {summary[:120]}\n\n"
        "A support agent from Venue Marketplace will contact you within **24 hours** at **info@venuemarketplace.com**.\n"
        "Please keep your ticket ID handy for future reference.\n\n"
        "Is there anything else I can help you with in the meantime?"
    )

# ─────────────────────────────────────────────────────────────────────────────
# TOOL — search_faq
# ─────────────────────────────────────────────────────────────────────────────

@tool
def search_faq(question: str) -> str:
    """
    Search the store's FAQ and knowledge base to answer common questions.
    """
    faqs = {
        "return": (
            "🔄 **Return Policy**\n"
            "We accept returns within **30 days** of purchase. Items must be in new and unused condition, "
            "with all original tags and labels attached, and in their original packaging.\n\n"
            "• **Exceptions:** Beauty Products, perishable goods, and personalized items cannot be returned.\n"
            "• **Fees:** A restocking fee applies to all returns. Products damaged by customer misuse may incur a higher fee.\n"
            "• **Shipping:** Return shipping charges will be paid or reimbursed by us.\n\n"
            "Send returns to: *Venue Marketplace Attn: Returns, 2121 Avenue of the Stars, 8th Floor, Los Angeles, CA 90067*.\n\n"
            "🔗 **Read more:** [Return Policy](https://venuemarketplace.com/return-policy/)"
        ),
        "refund": (
            "💰 **Refund Policy**\n"
            "Once we receive and inspect your returned item, please allow at least **7 days** to process your refund or exchange. "
            "We will notify you by email when your return has been processed. "
            "If you used Affirm financing, your loan will be adjusted or cancelled accordingly based on the refund.\n\n"
            "🔗 **Read more:** [Return Policy](https://venuemarketplace.com/return-policy/)"
        ),
        "payment": (
            "💳 **Accepted Payment Methods**\n"
            "We offer a variety of convenient payment methods:\n"
            "• Credit & Debit Cards (Visa, MasterCard, American Express, Discover)\n"
            "• PayPal (including Pay in 4)\n"
            "• Apple Pay\n"
            "• Google Pay (Gpay)\n"
            "• Buy Now, Pay Later (BNPL) through Affirm"
        ),
        "finance": (
            "📈 **Affirm Financing (Buy Now, Pay Later)**\n"
            "We offer flexible financing through Affirm for eligible products including Automotive, Electronics, Fashion, and Furniture. "
            "You can choose a repayment plan that fits your needs during checkout. "
            "Approval involves a quick credit check that will **not** affect your credit score.\n\n"
            "🔗 **Read more:** [Finance Policy](https://venuemarketplace.com/finance-policy/)"
        ),
        "affirm": (
            "📈 **Affirm Financing (Buy Now, Pay Later)**\n"
            "We offer flexible financing through Affirm for eligible products including Automotive, Electronics, Fashion, and Furniture. "
            "You can choose a repayment plan that fits your needs during checkout. "
            "Approval involves a quick credit check that will **not** affect your credit score.\n\n"
            "🔗 **Read more:** [Finance Policy](https://venuemarketplace.com/finance-policy/)"
        ),
        "privacy": (
            "🔒 **Privacy Policy**\n"
            "We value your privacy. We process your information solely to provide and improve our services, and we do not process sensitive personal data or collect data from third parties. "
            "If you would like to review, update, or delete your account data, please email us at **info@venuemarketplace.com**.\n\n"
            "🔗 **Read more:** [Privacy Policy](https://venuemarketplace.com/privacy-policy/)"
        ),
        "contact": (
            "📬 **Contact Us**\n"
            "You can reach our support team by email at **info@venuemarketplace.com** or **contact@venuemarketplace.com**.\n"
            "Our corporate address is: *2121 Avenue of the Stars, 8th Floor, Los Angeles, CA 90067*."
        ),
        "terms": (
            "📝 **Terms & Conditions**\n"
            "By using Venue Marketplace, you agree to our Legal Terms. Users must be 18 years of age or older. "
            "For full legal details, disputes, or intellectual property inquiries, please reach out to **contact@venuemarketplace.com**.\n\n"
            "🔗 **Read more:** [Terms & Conditions](https://venuemarketplace.com/terms-and-conditions/)"
        ),
    }

    q = question.lower()
    for keyword, answer in faqs.items():
        if keyword in q:
            return answer

    return (
        f"I couldn't find a specific FAQ answer for: _\"{question}\"_\n\n"
        "Would you like me to escalate this to our support team? "
        "Just say **yes** and I'll create a ticket for you."
    )

# ─────────────────────────────────────────────────────────────────────────────
# OTP MEMORY STORE
# ─────────────────────────────────────────────────────────────────────────────
OTP_STORE = {}
VERIFIED_EMAILS = set()

# ─────────────────────────────────────────────────────────────────────────────
# TOOL — send_verification_otp
# ─────────────────────────────────────────────────────────────────────────────
@tool
def send_verification_otp(email: str) -> str:
    """
    Send a 6-digit OTP to the user's email address for security verification.
    Call this IMMEDIATELY after the user provides their email address.
    """
    email_lower = email.lower().strip()
    
    # 🚨 GATEKEEPER: Stop the AI if it hallucinates or guesses an email
    if not email_lower or "@" not in email_lower or email_lower in ["[user email]", "user@example.com"]:
        return "ERROR: You cannot send an OTP because you do not have the user's real email. You MUST output exactly [FORM:IDENTITY] to ask them for it."

    otp = str(random.randint(100000, 999999))
    OTP_STORE[email_lower] = otp

    # Keep the terminal printout as a backup for debugging
    print(f"\n{'='*50}", flush=True)
    print(f"🔐 SECURITY ALERT: OTP for {email_lower} is {otp}", flush=True)
    print(f"{'='*50}\n", flush=True)

    # ─── REAL EMAIL LOGIC ───
    sender_email = os.getenv("SMTP_EMAIL")
    sender_password = os.getenv("SMTP_PASSWORD")

    if not sender_email or not sender_password:
        print("⚠️ WARNING: Email not sent. SMTP credentials missing in .env", flush=True)
        return "Success: OTP generated (Development Mode - printed in terminal only). Ask the user for the code."

    try:
        # Create the email message
        msg = EmailMessage()
        msg.set_content(
            f"Hello,\n\n"
            f"Your verification code for Venue Marketplace support is: {otp}\n\n"
            f"Please enter this 6-digit code in the chat widget to proceed with your request.\n\n"
            f"If you did not request this, please ignore this email."
        )
        msg['Subject'] = "Your Support Verification Code"
        msg['From'] = f"Venue Marketplace AI <{sender_email}>"
        msg['To'] = email_lower

        # Send via Gmail SMTP
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(sender_email, sender_password)
            server.send_message(msg)
            
        print(f"✅ Email successfully sent to {email_lower}", flush=True)
        return "Success: OTP generated and sent to the user's actual email address. Ask them to check their inbox."
        
    except Exception as e:
        print(f"❌ ERROR sending email: {e}", flush=True)
        return "Error: Failed to send the email due to a system error. Tell the user you are having technical difficulties sending the email."

# ─────────────────────────────────────────────────────────────────────────────
# TOOL — verify_otp
# ─────────────────────────────────────────────────────────────────────────────
@tool
def verify_otp(email: str, otp_code: str) -> str:
    """
    Verify the 6-digit OTP code provided by the user.
    Call this when the user gives you the code.
    """
    email_lower = email.lower().strip()
    otp_code = str(otp_code).strip()

    if email_lower not in OTP_STORE:
        return "Error: No OTP was sent to this email, or it expired. Please send a new one."

    if OTP_STORE[email_lower] == otp_code:
        VERIFIED_EMAILS.add(email_lower)
        del OTP_STORE[email_lower] # Clear it so it can't be reused
        
        # 🚨 THE FIX: Force the AI to call the order tool immediately!
        return f"Success: Email verified! CRITICAL NEXT STEP: You MUST now immediately call the `list_customer_orders` tool using the email '{email_lower}'. Do not reply to the user until you have retrieved the order data."
    else:
        return "Error: Invalid OTP code. Ask the user to try again."