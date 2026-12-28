// Helpers for showing staff how portal messages reach clients by text.

// Must match SMS_SENDER_NAME in the backend .env (default below).
export const SMS_SENDER_NAME = "Davis, Saperstein & Salomon"

// What the client's phone shows. Mirrors build_client_text() in backend/app/services/sms.py.
export const buildClientText = (senderFirstName, content) => {
  const who = senderFirstName ? ` - ${senderFirstName}` : ""
  return `${SMS_SENDER_NAME}${who}: ${(content || "").trim()}`
}

// GSM-7 is the standard texting alphabet: 160 characters per text, 153 per part when split.
// Anything outside it (emoji, curly quotes, many accented letters) switches the whole text
// to Unicode: 70 per text, 67 per part. Extended GSM characters count as two.
const GSM_BASIC =
  "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?" +
  "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
const GSM_EXTENDED = "^{}\\[~]|€\f"

export const countTextParts = (text) => {
  let units = 0
  let unicode = false
  for (const ch of text) {
    if (GSM_BASIC.includes(ch)) units += 1
    else if (GSM_EXTENDED.includes(ch)) units += 2
    else { unicode = true; break }
  }
  if (unicode) {
    const len = [...text].length
    return len <= 70 ? 1 : Math.ceil(len / 67)
  }
  return units <= 160 ? 1 : Math.ceil(units / 153)
}

// "+12015550123" -> "(201) 555-0123"; other formats are shown as stored.
export const formatPhone = (phone) => {
  const m = /^\+1(\d{3})(\d{3})(\d{4})$/.exec((phone || "").replace(/[\s().-]/g, ""))
  return m ? `(${m[1]}) ${m[2]}-${m[3]}` : phone
}

// Where texts for this case go, from the first client on the case.
export const getTextingTarget = (caseData) => {
  const client = caseData?.clients?.[0]
  const profile = client?.client_profile
  if (!client) return { mode: "none", reason: "No client on this case. Messages stay in the portal." }
  if (!profile?.phone) return { mode: "none", client, reason: "No mobile number on file. Messages stay in the portal." }
  if (profile.sms_opted_out)
    return { mode: "none", client, reason: `${client.name} opted out of texts. Messages stay in the portal.` }
  return { mode: "text", client, phone: formatPhone(profile.phone) }
}

const RAW_ERROR_RE =
  /unable to create record|authentication failed|https?:\/\/|\b(?:AC|SM|MG|PN)[0-9a-f]{32}\b|\btwilio\b|with status \d+|\bhttp\s+\d{3}\b|traceback|exception/i

const KNOWN_ERROR_BY_CODE = {
  20003: "Texting service isn't available right now. Please let an admin know.",
  20005: "Texting service isn't active right now. Please let an admin know.",
  21211: "The phone number isn't valid.",
  21408: "Texting to this country isn't enabled.",
  21606: "Texting isn't set up properly right now. Please let an admin know.",
  21608: "This texting account is in trial mode and can't text this number.",
  21610: "The client has opted out of texts (replied STOP).",
  21612: "This number can't be texted right now.",
  21614: "This number can't receive texts (probably a landline).",
  21617: "The text was too long to send.",
  30003: "The phone is off or unreachable.",
  30004: "The client's carrier blocked the text.",
  30005: "The number doesn't exist or is no longer in service.",
  30006: "This number can't receive texts (landline or unreachable carrier).",
  30007: "The carrier filtered the text as possible spam.",
  30008: "The carrier couldn't deliver the text.",
  30034: "Texts are blocked until the firm's texting registration is approved.",
}

// Never show raw Twilio logs, account SIDs, or URLs in the UI.
export const sanitizeTextError = (error) => {
  const text = (error || "").trim()
  if (!text) return null
  if (!RAW_ERROR_RE.test(text)) return text
  if (/authentication failed|not active/i.test(text)) {
    return KNOWN_ERROR_BY_CODE[20003]
  }
  const codes = text.match(/\b\d{5}\b/g) || []
  for (const code of codes) {
    if (KNOWN_ERROR_BY_CODE[code]) return KNOWN_ERROR_BY_CODE[code]
  }
  return "Couldn't send right now. Try again or let an admin know."
}

export const formatDeliveryError = (error) => {
  const reason = sanitizeTextError(error)
  return reason ? `Text not delivered: ${reason}` : "Text not delivered."
}

// The line under a staff message that says what happened to its text.
export const describeTextStatus = (status, error) => {
  switch (status) {
    case "sending": return { tone: "muted", label: "Sending text…", busy: true }
    case "sent": return { tone: "muted", label: "Texted" }
    case "delivered": return { tone: "muted", label: "Delivered", done: true }
    case "simulated": return { tone: "muted", label: "Text simulated (test mode)" }
    case "failed": return { tone: "danger", label: formatDeliveryError(error) }
    case "opted_out":
    case "no_phone": return { tone: "warning", label: `Portal only: ${error || "not texted"}` }
    default: return null
  }
}
