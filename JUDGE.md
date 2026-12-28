# PawTwin | From a first letter to a reviewed gift

**RC8 local walkthrough · One visitor, three role tabs, 30 minutes**

Warm Paws, the pen pals and the rescue cases are fictional. The photos are real and attributed. **RM 0 leaves your account. RM 0 reaches a shelter.** No payment or contact details are needed.

Open the [standalone preview](http://127.0.0.1:8739/) after [local setup](deploy/LOCAL.md). Choose English or 中文. Select **Start a private demo** and keep the **Try the three roles** tab open without reloading it. Allow the role tabs to open on this local site. To try a narrow screen, resize the browser on the same machine. The local address works only on that machine.

## 1. Choose how to meet

Select **Open owner view**. Try either route.

- **With a pet.** Choose the Milo cat sample or use an authorized photo of a single animal without people, addresses or readable tags. Try tapping an off-center face to frame it. With a small file, the editor explains why a larger original can help. The warning appears when DINOv2 must enlarge the short edge. It never blocks a valid search. Reset the frame for the Milo example. Check the species, then select **Find my twins**. Open **What made them a match?** and choose a tile. A tile replaces 112 × 112 pixels with the mean color of the 224 × 224 model input. Compare the original and masked leaders and the gap between the two highest scores. Gaps under 0.001 are labeled **Too close**. This check covers just the original three. The gallery is not searched again. To compare a color baseline, select **Edit photo** and select **Search options** → **Compare colors only · HSV**.
- **Without a pet.** Select **No pet? Choose a pen pal**, choose Dogs and pick Toffee. Select **Me** to receive letters yourself. To meet a different animal, try **Surprise me with a dog**. It samples among that species’ remaining pen pals in this room. Nobody is assigned a gift. Continue with step 2.

On the photo route, pick a match. Try **Postcard**, **Poster** or **Wallpaper**. Add a nickname or note, choose **Apply edits** and then **Download free postcard** or the corresponding poster or wallpaper button. Choose **Write to Maple** if you selected Maple. The name on this button follows your choice. Select **My pet** for a pet-to-pet exchange.

## 2. Follow a conversation

1. Use a nickname and choose **Start writing**. Try **I saved you a seat.** and **Send & get a reply**. Select **Save PNG** to keep the illustrated letter. Downloading is free.
2. Select **Reply**, type a short note and choose **Send & get a reply**. Open **In reply to** on that new letter to find the earlier message. The app uses prewritten stories. Custom notes receive a general reply. Staff and reviewers cannot read the conversation.
3. Choose **Turn on letters** → **Skip 30 days** → **Confirm skip**. Open the new letter and use **Save PNG** again. With Milo and Maple, the instant reply points to chapter 1. The day 30 letter is chapter 1 and its bookmark is `MAPLE-PET-02`. Keep it for step 5. Try **Turn off**. The simulation advances only this pen pal’s clock. It cannot extend the 30-minute room or trigger a recurring gift. Stop at day 30 if you want to try support next. New case gifts close on day 90.

## 3. Follow one pet-specific gift

| Role | Action | Checkpoint |
|---|---|---|
| Owner | Choose **Support Maple** (or the name you selected), select RM 20 and check the pet name. Choose **Confirm simulated gift**. | The assumed fee is RM 1.60. The pending net amount of RM 18.40 reserves space under the RM 50 net cap. |
| Shelter staff | In the original tab, choose **Open pet cases**. Select the same pet and **Verify net amount**. Try `17.40`. The mismatch leaves the order pending. Enter `18.40` and confirm. | RM 18.40 is now available only to this case. |
| Shelter staff | Enter a simulated expense of **10.00**, select **Log food** and confirm. | The owner cannot see the draft. Approved spending stays at zero. |
| Reviewer | From the original tab, choose **Review pet cases**. Check the pet ID and amount, select **Approve and share** and confirm. | The approved expense is RM 10.00. The remaining balance is RM 8.40. |
| Owner | Select **Progress** → **Refresh**. | Food spending is visible. The case can accept another RM 31.60 net. Spending does not reset the cap. |

**Save the care edition.** After the expense is approved, choose **Open stamped letter** under **Progress**. Try the **Care stamp** toggle, then save the PNG with the stamp on. Its perforated band records the reviewed category. The PNG includes the nickname, story and any next-chapter code. Use a pseudonym and check the preview before sharing. It omits amounts and order IDs. The mark is fictional and cannot prove a payment. Pending gifts and unapproved drafts do not produce a stamp. The standard postcard and letters stay free.

The staff member enters a simulated settlement amount. The server checks it against the quote for this pending order. No real payment or evidence file is involved. When the owner returns to an open **Progress** tab it checks once for updates. **Refresh** also works manually. Use **Refresh cases** in the office after another tab changes a record. To test rejection, reject the draft before approval, observe the unchanged balance, then have staff submit it again. For a complete rehearsal, log the remaining RM 8.40 as fictional routine care and approve that draft. Once no funds or pending orders remain, staff can propose **Mark as adopted**. The reviewer’s approval closes gifts and stops scheduled mail. Approved case updates are final in the room.

The staff worksheet also has a monthly budget. First leave the default 10 offers of RM20 each. With one pet, two whole gifts fit and leave RM36.80. With equal choice among the three suggestions for each of 20 measured queries, the expected total is RM181.37. The comparison assumes independent choices, no smaller top-ups, no redirects and empty cases. It does not measure giver preferences. In the actual simulation you can voluntarily choose a smaller final gift. After two RM20 gifts, a separate RM14.64 offer would add exactly RM13.20 in net care if confirmed and verified.

Try changing the hosting assumption from 2 GB to 4 GB. Ten RM20 gifts spread across enough cases still leave RM184 for care. Separately funded costs rise from RM141.05 to RM194.85 under the example tax and review assumptions. This calculator has no access to either balance.

## 4. Optional comparison with the shared food fund

This exercise creates a separate simulation. Select **Back to studio**. If you came directly to Pen Pals, first choose a sample and create a keepsake. In the studio, choose **Try shared food fund** → **RM20** → **Review demo order** → **Confirm demo · No charge**.

From the original tab choose **Open worksheet**. In that tab, choose **Food fund** and **Refresh orders**. Expect just one shared gift, even if you also completed the case above. For one shared RM 20 gift in the current UTC month, enter these practice figures.

| Funds | Value | Feeding log | Value |
|---|---:|---|---:|
| Simulated net | 18.40 | Target animal-days | 20 |
| Spending | 12.00 | Animal-days fed | 15 |
| Balance | 6.40 | Shortage days in 28 days | 1 |
| Reference | FUND-01 | Log reference | LOG-01 |

Try 17.40 as the net first and check the mismatch. Correct it to 18.40, tick the reconciliation box and select **Save private draft**. From the original tab choose **Open review**. Choose **Monthly report**, then **Refresh orders**. Inspect the draft and select **Show report to owners**. Return to the original owner tab and check the shared fund status. Look for **Included** and open **Fund breakdown and feeding log** to see **75%** feeding progress. Reviewers can choose **Withdraw report** to put the gift back into pending status. The log records 15 out of 20 animal-days. One animal-day means feeding one animal for a day. The log is entered independently of the amount spent.

## 5. End the demo

Save your letter as a PNG before closing the room. Choose **End and delete** in the original role selector. Close the other tabs. Downloads stay on your device. The owner photo session may expire after 15 idle minutes. If a role tab loses access while the room still exists, select **Renew access** from the original tab and reopen the roles. Old tabs and unsaved work will be lost. Renewal preserves the original expiry. If you lose the role selector, start a fresh demo.

**Continue the story after deletion.** In a fresh demo choose Open owner view → Pen Pals → Have a story bookmark? Enter the printed chapter code, for example `MAPLE-PET-02`, and select Check chapter. A blank nickname confirms that you are starting a new conversation. Enter any nickname and choose **Open chapter**. The public code selects a story. It gives no access to private mail, the previous room, gifts or a subscription.

[Writeup](WRITEUP.md) · [Retrieval experiment](notebooks/README.md) · [Input provenance](origins/README.md)
