# From here to the first sale

Everything below is free to set up. Do the parts in order; part 1 and the bKash half of part 2 are enough for a
first sale in Bangladesh. Checked on 24 December 2026.

## 1. Put the site online

1. **Database.** Make a free account at [neon.com](https://neon.com), create a project in Singapore, and copy the
   connection string. (Render's own free database is deleted after 30 days, so don't use it.)
2. **Site.** Make a free account at [render.com](https://render.com) with GitHub. Then press **Deploy to Render** in
   the README. Render reads `render.yaml` and asks for:

| It asks for | What to type |
|---|---|
| `DATABASE_URL` | Neon's connection string |
| `OWNER_LOGIN_EMAIL`, `OWNER_LOGIN_PASSWORD` | Your admin login: an email you won't use to sign up on the site, and a new password of 12 or more characters |
| `CONTACT_EMAIL`, `LEGAL_NAME`, `LEGAL_UPDATED` | Shown on the privacy and terms pages. Read both pages before you open |
| `BKASH_NUMBER`, `TELEGRAM_...` | Leave empty for now |

3. Wait for the build, open the address it gives you, and make a resume and a PDF.

What free costs you: the site sleeps after 15 quiet minutes and takes about a minute to wake. Open it yourself just
before you share it. Password-reset emails need an email provider (`EMAIL_...` in `.env.example`; Render's free plan
blocks the usual email ports, so use a provider that offers port 2525).

## 2. Take money

### bKash, for Bangladesh

1. Open a **bKash Personal Retail Account**. It needs your National Identity Card, no trade licence. bKash asks for a
   number that has never had a bKash account, so use a new SIM. It can receive up to ৳30,000 a day and ৳500,000 a
   month, free. Your ordinary bKash account is meant for personal use; ask bKash (16247) before selling with it.
2. In Render, open your service > Environment. Set `BKASH_NUMBER` to it and `PAYMENTS_OPEN` to `True`.
3. **Get told at once.** In Telegram, message `@BotFather`, send `/newbot`, and put the token it gives you in
   `TELEGRAM_BOT_TOKEN`. Send your new bot any message, open `https://api.telegram.org/bot<token>/getUpdates`, and put
   the number after `"chat":{"id":` in `TELEGRAM_CHAT_ID`.
4. **When a payment comes:** the message holds the TrxID. Find it in your bKash app, check the amount, open the link,
   tick the payment, and choose **Approve**. If it isn't there, choose **Reject**.

Buyers get Premium for up to 24 hours while you check, once per account, so nobody waits at 2 AM. To switch that off,
set `BKASH_PROVISIONAL_HOURS` to `0`.

### Cards, for everyone else

[Polar](https://polar.sh) sells for you, handles tax, and pays out to Bangladeshi bank accounts. No monthly fee:
5% + $0.50 a sale, 1.5% more for cards from outside the US, plus payout fees. (Not Lemon Squeezy, closed to new sellers
since November 2026; not Dodo Payments, closed to new sellers from Bangladesh since March 2026.)

1. Make an account and finish its identity check. They look at the live site, so do part 1 first.
2. Make four **one-time** products and a checkout link for each: 30 days at $12 and $3, one year at $99 and $25.
   Set each link's success URL to `https://YOUR-ADDRESS/premium/`.
3. Settings > Webhooks: add `https://YOUR-ADDRESS/premium/webhooks/polar/` with the events `order.paid` and
   `order.refunded`. Put its secret in `POLAR_WEBHOOK_SECRET`.
4. Set `POLAR_HIGH_MONTH` ($12), `POLAR_HIGH_YEAR` ($99), `POLAR_LOW_MONTH` ($3) and `POLAR_LOW_YEAR` ($25), each as
   `checkout link|product id`.
5. Try it in Polar's sandbox first. Don't test with your own real card: Polar treats that as fraud.

## 3. Find the first buyer

People pay in the week they're applying. Go where that is happening.

1. **Ten people, by hand.** Final-year students and recent graduates in university groups you're already in. Offer to
   fix their resume with them, on the site. Watch where they get stuck: that's worth more than the ৳99.
2. **Then post**, in Bangladeshi job and university groups that allow it:

> আপনার পুরোনো সিভিটা দিন, চাকরির বিজ্ঞপ্তিটা পেস্ট করুন। কোন কোন শব্দ বাদ পড়েছে সাথে সাথে দেখাবে। পিডিএফ ডাউনলোড ফ্রি,
> সাইন-আপও লাগে না। বানিয়েছি আমি, কোথায় সমস্যা হচ্ছে জানালে ঠিক করে দেব। [link]

> I got tired of resume builders that ask for a card at the download button, so I built one that doesn't. Drop in your
> old resume, paste a job post, see what's missing. The PDF is free and nothing renews. I'd love to know where it breaks. [link]

3. **Let search find you.** Add the site to Google Search Console and submit `/sitemap.xml`. The example resumes and free
   tools are pages people already search for. This takes months, not days.

## 4. Or sell the whole thing

A buyer pays for proof. Before you list it, have it live, with a month of visitor numbers and at least a few real sales.
What you'd hand over: this repository, the domain, the Android and Windows apps with their signing keys, and the
accounts for hosting. Check first that the name is free to sell: "Seamline" hasn't been searched for trademarks.
