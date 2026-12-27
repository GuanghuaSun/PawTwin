# PawTwin | A letter from your pet’s look-alike

> **Milo** · I saved you a seat.  
> **Maple** · I’ll bring a cardboard box. You sit left, I’ll sit right. Both tails hang out.

Milo is the cat in a visitor’s photo. Maple is the first cat PawTwin suggests. Milo’s owner puts both faces on a postcard and writes to Maple in Milo’s name. A month later, Maple has plans for the box.

> A post office in our box! You choose the sign. I’ll cut a round little window.

**Would someone who wants that second letter choose to help feed its sender?** Visitors choose an animal, track spending and return for another chapter.

**All funding is simulated. RM0 charged. RM0 received.** Warm Paws, its cases and the correspondence are fictional. The credited photographs make no claim about any pictured animal’s welfare.

## Try the premium feature

Choose **Start a private demo**, then **Open owner view**. Keep the role tab open. Try Milo or upload an authorized photo. Tap an off-center face to adjust the frame. Find three look-alikes and choose any one. A visitor without a pet can select **No pet? Choose a pen pal** and receive letters personally.

Save a personalized postcard (3000 × 2160), poster (3000 × 4000) or wallpaper (1440 × 3200). For the filmed example, choose Maple. **Write to Maple** carries the selected animal’s ID from the portrait into the conversation and care record. Select **My pet**, send the seat invitation and save the illustrated reply.

**Turn on letters** and skip 30 days to open chapter one. Save its PNG. To try support, stay in this room. Later, start a fresh room. Under **Pen Pals**, use **Have a story bookmark?** and enter `MAPLE-PET-02`. Choose a fresh nickname for chapter two. The public code carries only character, recipient type and chapter. It cannot recover messages or gifts.

Cats and dogs write to people or pets. Each of four prewritten storylines offers 12 replies and 12 monthly chapters in English and Chinese. Custom notes get a general reply. Readers can stop anytime. The demo advances its own clock and sends no external messages.

**Keepsakes and letters are free.** Readers can offer RM5, RM10 or RM20 for their pen pal or keep writing without giving. Requests for money stay outside the animal’s voice. Every gift requires fresh consent. There is no recurring charge. Only reviewed records can describe spending.

## Why did Maple come first?

Choose cat or dog. Meta’s frozen DINOv2 ViT-S/14 compares the selected photo with 30 same-species portraits. The gold frame shows the model’s view. I resize the short edge to 256 pixels, take a 224 × 224 crop and normalize a 384-dimensional vector. The CPU service caches gallery vectors, excludes exact pixel duplicates and ranks by cosine similarity. A 192-bin HSV color histogram provides a baseline and fallback.

Choose **What made them a match?** I cover one quadrant at a time with the image’s mean color and rescore the same candidates. Covering Milo’s upper left drops Maple’s score from 0.738 to 0.432. The tile includes both face and background. This test measures sensitivity. It cannot establish identity, kinship or need.

## What does the notebook establish?

**Shortlist Lab** runs offline without photos or weights. It computes HSV on synthetic scenes, rebuilds rankings from 14,640 measured similarity scores and models how concentrated recommendations can limit funding. In a separate image workflow, I reproduced every score locally from 84 licensed Wikimedia Commons photos and the frozen checkpoint. The app matched all 144 reference positions (24 inputs × two methods × three places).

The live search encodes each visitor’s chosen crop. Across 100 searches in five concurrent local Chrome profiles, the time from a click to three decoded previews was 563 ms at p95, excluding upload.

**Can we recover a known source?** For each of 60 gallery photographs I changed the query and searched the original gallery. A random ranking would average six hits per row.

| Original in the first three of 30 | DINOv2 | HSV |
|---|---:|---:|
| Brightness increased 20% | 60/60 | 53/60 |
| Center half of each dimension | 60/60 | 49/60 |
| Upper-left quarter | 57/60 | 48/60 |

The last test was exploratory. One crop kept chair legs and lost the corgi’s face. Both methods ranked the original tenth. A center crop of the same area put it first. I also paired 60 portraits into 30 scenes. Ideal framing raised DINOv2 top-three recovery from 55 to 60 of 60 sources. The two targets in each scene shared one initial ranking.

**Do recommendations survive an edit?** Excluding the four examples, I brightened 20 other photos. DINOv2 retained 58 of 60 suggestions versus HSV’s 25, ignoring order. I resampled paired queries within species. DINOv2 kept 1.65 more suggestions per query on average (95% bootstrap interval 1.30 to 2.00). Keeping the central 90% of each dimension gave 54 each. This supports the default under lighting changes. These small tests cannot tell us which animal an owner prefers.

## Follow RM20 through three roles

| Action | What changes |
|---|---|
| Owner chooses **Support Maple** | With an assumed fee of RM1 plus 3%, RM18.40 awaits verification. |
| Staff select **Open pet cases** and verify | RM18.40 is available for Maple alone. |
| Staff log RM10 for food | The draft stays private. The balance holds. |
| Reviewer selects **Review pet cases** and approves | The owner refreshes **Progress** and sees RM10 spent and RM8.40 left. |

Pending and verified gifts count toward a net limit of RM50 per animal per room. Spending never reopens capacity. Gifts stop on day 90. Staff must clear pending orders and the balance before closure. The shared food fund has a separate ledger, a ten-minute cooldown after confirmation and its own feeding log. The cooldown does not block individual gifts.

One tester controls three tabs. The server rejects stale updates and keeps private mail out of both shelter views. The browser sends redrawn pixels without filenames or EXIF. Photo sessions can expire after 15 idle minutes. Rooms expire after 30 minutes. Downloads stay on your device.

I simulated lost responses for both funds. Checking each ledger showed one gift without a second submission. A live pilot needs verified cases, staff accounts, spending evidence, refunds and consent. Count each payment once, after confirmation by the shelter’s payment provider.

## How do gifts compare with monthly costs?

A 61-minute local test used two logical CPUs and 1,280 MiB of RAM. Five-session bursts completed 925 searches across 20 reused photos and 310 simulated rescue cases. HTTP p95 was 0.87 s for search and 3.35 s for explanations, excluding upload and browser work.

Assume 1,000 monthly active visitors, 3,000 searches and 15 GB outbound. Scaling measured response bodies gives 4.1 GB with one postcard per visitor or 17.5 GB with all three designs per search, before mail, shelter activity and retries. Budget for a [2 GB Linux instance](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-bundles.html) including CPU inference (US$12) and a [10 GB clean snapshot](https://aws.amazon.com/lightsail/pricing/) (US$0.50). At [RM4.1515 per dollar on 24 December 2026](https://data.bnm.gov.my/data-catalogue/exchangerates_daily_1200) and [illustrative 8% tax](https://aws.amazon.com/tax-help/malaysia/), that is RM56.05. Add RM60 for two maintenance hours and RM2.50 per accepted gift for five minutes of review.

| RM20 gifts across eligible cases | Shelter net | Separately funded cost | Difference |
|---|---:|---:|---:|
| 2 (0.2%) | RM36.80 | RM121.05 | −RM84.25 |
| 10 (1%) | RM184.00 | RM141.05 | +RM42.95 |

A verified shelter would collect directly and keep the net. PawTwin takes no commission. An operator or sponsor must cover costs separately. None has committed. Eight RM20 gifts would exceed the modeled cost. A 4 GB host raises that threshold to eleven. Try changing these assumptions in the staff worksheet. Domain, monitoring, refunds and extra support remain unpriced.

**What if everyone picks Maple?** Ten RM20 gifts need at least five cases with capacity. Maple alone can accept just two. Shortlist Lab models ten choices drawn with replacement from the 20 original DINOv2 first matches. With shared caps, the expected net for care rounds to RM176.07. The demo isolates rooms. This scenario assumes demand and never redirects excess gifts.

## Will visitors return?

No independent sample establishes giving or retention. My first proposed shelter rehearsal randomly assigns up to 24 consenting adults to free keepsakes alone or keepsakes with letters, with identical optional gift cards. After 14 days or 24 assignments, compare verified simulated gifts per assigned visitor, including exits. Pause on pressure or payment confusion.

A later pilot with consent would measure voluntary returns on days 30–36, settled net per assigned visitor, refunds and staff minutes. Skipping ahead demonstrates the mailbox. The real test is whether someone comes back to see what happened to that cardboard box.

*Original text © 2026 Guanghua Sun · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).*
