/* Duvale Priory: enquiry sending, shared by every page.
 *
 * Enquiries are delivered by Web3Forms (https://web3forms.com), a free form
 * service for static sites. To switch it on:
 *   1. Go to web3forms.com, enter info@duvalepriory.co.uk and confirm the email.
 *   2. Paste the access key it sends below, in place of YOUR_WEB3FORMS_ACCESS_KEY.
 * Until a key is added, the forms fall back to opening the visitor's email app,
 * so nothing breaks while the site is being previewed.
 */
(() => {
  const ACCESS_KEY = 'YOUR_WEB3FORMS_ACCESS_KEY';
  const TO = 'info@duvalepriory.co.uk';

  const ready = () => !/^YOUR_/.test(ACCESS_KEY);

  /* fields: { subject, name, email, phone, message, ...anything else }
   * Resolves on success; rejects with an Error whose message is safe to show. */
  async function send(fields, form) {
    // Honeypot: a hidden field real visitors never fill. Bots usually do.
    const trap = form && form.querySelector('input[name="botcheck"]');
    if (trap && trap.checked) return; // pretend it worked

    let res;
    try {
      res = await fetch('https://api.web3forms.com/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({
          access_key: ACCESS_KEY,
          from_name: 'Duvale Priory website',
          replyto: fields.email,
          ...fields,
        }),
      });
    } catch {
      throw new Error(`Your enquiry didn't send because the connection dropped. Try again, or email ${TO}.`);
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.success === false) {
      throw new Error(`Your enquiry didn't send. Try again in a minute, or email ${TO}.`);
    }
  }

  const mailto = (subject, body) =>
    `mailto:${TO}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;

  window.DuvaleEnquiry = { ready, send, mailto, TO };
})();
