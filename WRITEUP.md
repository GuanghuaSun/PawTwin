# PawTwin | A letter from your pet’s look-alike

> **Milo** • I saved you a seat.  
> **Maple** • I’ll bring a cardboard box. You sit left, I’ll sit right. Both tails hang out.

A visitor uploads a photo of Milo the cat. Maple comes first in his search. Milo’s owner puts the two cats on a postcard and sends that invitation in Milo’s name. A month later, Maple has plans for the box.

> A post office in our box! You choose the sign. I’ll cut a round little window.

**Would someone who wants the next letter help feed its sender?** PawTwin lets readers choose a pen pal, offer a voluntary gift to that animal alone and check how the shelter accounts for it. The premium keepsake is a letter stamped with a reviewed care milestone. Giving alone never earns the stamp.

**All money is simulated. RM0 charged. RM0 received.** Warm Paws, the cases and the correspondence are fictional. The credited photographs imply nothing about the animals’ welfare.

## Try it with or without a pet

Select **Start a private demo** → **Open owner view**. Keep the first tab for the other roles. To reproduce the film, use Milo with the original crop and DINOv2. Or upload an authorized photo of one cat or dog and tap to frame the face. Check the species and select **Find my twins**. The film follows Maple, his first match. The gallery follows Poppy, his second. Pick a portrait and personalize a postcard (3000 × 2160), poster (3000 × 4000) or wallpaper (1440 × 3200).

For Milo, select Maple → **Write to Maple** → **My pet**. Choose **Start writing**, select the preset **I saved you a seat.** and press **Send & get a reply**. Without a photo, select **No pet? Choose a pen pal** → Dogs → Toffee → **Me** and send a greeting. Choose **Turn on letters** → **Skip 30 days** → **Confirm skip** and save the next chapter as a PNG. **Stay in this room at day 30.** New gifts close on day 90.

Letters and artwork are free. Each of four bilingual stories has 12 prewritten replies and 12 monthly chapters. Custom notes get a general reply. The clock is simulated. No animal requests money. No external messages are sent.

## How RM20 becomes a stamp

1. **Owner** → **Support Maple**. Choose RM20 and confirm. The assumed fee is RM1 plus 3%. The pending RM18.40 reserves room under Maple’s RM50 net cap. Every new gift needs fresh consent.
2. **Shelter staff** → **Open pet cases**. Under **Verify net amount**, try 17.40. The mismatch leaves the order pending. Confirm 18.40, then log RM10 for food. The draft stays private.
3. **Reviewer** → **Review pet cases** → **Approve and share**. The owner selects **Progress** → **Refresh** to see RM10 spent and RM8.40 available. Spending never reopens capacity.

Choose **Open stamped letter**. Leave **Care stamp** on and select **Save PNG**. The stamp records the approved category. It cannot prove payment. The download includes a nickname and possibly a public bookmark. Check both before sharing. Amounts and order IDs stay off the artwork.

**Now try a fresh room.** Enter `MAPLE-PET-02` under **Pen Pals** → **Have a story bookmark?** The code opens the story’s next chapter with a new nickname. It restores no conversations, orders or subscription.

One tester controls the three tabs. The server checks roles and rejects stale edits. Staff cannot read letters. The browser strips EXIF and filenames. Rooms expire after 30 minutes. Bounded queues limit expensive work.

In a live pilot a verified shelter would collect directly and keep the net. PawTwin takes no commission. That requires separate staff identities, verified cases, spending evidence, rate limits, refunds and payment-provider confirmations counted once per settlement. Typing a matching amount proves only arithmetic.

## Why Maple?

A frozen DINOv2 ViT-S/14 encoder compares a query with 30 same-species portraits. I resize the short edge to 256 pixels, crop to 224 × 224 and normalize a 384-dimensional vector. The CPU service caches gallery vectors, excludes pixel duplicates and ranks by cosine similarity. A 192-bin HSV color histogram supplies the baseline and fallback.

Open **What made them a match?** Covering the upper left with the input’s mean color drops Maple’s score from 0.738 to 0.432. Olive leads among the original three. The app shows the top-two gap and flags margins under 0.001. A tile can mix face and background. In a separate full-gallery check, 4 of 80 masks on 20 non-demo queries put a previously unlisted portrait first. The result describes sensitivity within three candidates. It cannot establish identity or kinship.

## Will the same faces come back?

Open **Shortlist Lab** in **Project Files** and use **Run All** on CPU with no attachments or internet. It computes HSV on synthetic scenes and reconstructs rankings and funding scenarios from 14,640 previously measured scores. The separate image experiment uses 84 licensed Wikimedia Commons photographs and a frozen checkpoint. The application reproduced all 144 reference positions across 24 inputs, two methods and three ranks.

| Source recovered in the first three of 30 | DINOv2 | HSV |
|---|---:|---:|
| 20% brighter | 60/60 | 53/60 |
| Central half of each dimension | 60/60 | 49/60 |
| Upper-left quarter | 57/60 | 48/60 |

Random ranking would average six hits per row. The last crop was exploratory. One crop kept chair legs and lost a corgi’s face. Both methods ranked the source tenth. A central crop of the same size put it first. That is why the visitor can adjust the frame.

For **20 other queries**, excluding the four examples, brightening kept 58 of 60 suggestions with DINOv2 versus 25 with HSV, ignoring order. Paired resampling of queries within species gave a mean advantage of 1.65 suggestions per query (95% bootstrap interval 1.30 to 2.00). A 90% center crop kept 54 each. Additional local tests kept 58 each at JPEG quality 55 and 51 versus 59 at 160 pixels on the long edge. Both kept the first choice on 19 of 20 thumbnails. DINOv2 lost more lower positions. The app warns when the short edge needs enlargement. Stability cannot establish human preference.

## What would it cost?

For **1,000 monthly active users**, assume 3,000 searches and 15 GB outbound. Budget US$12 for a [2 GB Linux instance](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-bundles.html) running CPU inference. Add US$0.50 for a [10 GB clean snapshot](https://aws.amazon.com/lightsail/pricing/). At [RM4.1515 per dollar on 24 December 2026](https://data.bnm.gov.my/data-catalogue/exchangerates_daily_1200) and [illustrative 8% tax](https://aws.amazon.com/tax-help/malaysia/), that is RM56.05. Add RM60 for two maintenance hours and RM2.50 per accepted gift for five minutes of review.

| RM20 gifts with enough case capacity | Shelter net | Separately funded cost |
|---|---:|---:|
| 2 (0.2%) | RM36.80 | RM121.05 |
| 10 (1%) | RM184.00 | RM141.05 |

Eight such gifts exceed modeled costs. A 4 GB instance raises that threshold to eleven. An operator or sponsor must cover costs separately. None has committed. Domain, monitoring, refunds and extra support remain unpriced.

Before the interface update, five simultaneous visitors received complete prints in 0.97 s at the 95th percentile with two local cores and 1,280 MiB. A sustained 0.4-core quota raised that to 3.91 s (60 byte-matched pairs). The final build delivered 2,880 prints over 63.8 minutes locally (P95 1,004 ms). Actual [burst credits](https://docs.aws.amazon.com/lightsail/latest/userguide/baseline-cpu-performance.html) and network delays need host testing.

**What if everyone chooses Maple?** Try ten RM20 offers in the staff worksheet. Maple alone can accept two. Draw each query independently and uniformly from the 20 measured examples, with replacement. Always choosing the DINOv2 leader yields RM176.07 in expected care funds. Choosing uniformly among the three yields RM181.37, but only RM163.71 with nine offers. We assume shared empty cases, whole gifts and no redirects. Demo rooms are separate.

## Would readers return?

Giving and repeat visits remain unmeasured. In a proposed rehearsal, randomly offer up to 24 consenting adults free keepsakes alone or keepsakes plus letters. Use the same optional gift prompt in both groups. At 14 days or 24 assignments, compare verified simulated gifts per assigned visitor, including exits. Pause on pressure or payment confusion. A later pilot would track voluntary returns on days 30–36, settled net, refunds and staff minutes. The real test is who comes back to that cardboard box.

*Original text © 2026 Guanghua Sun · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).*
