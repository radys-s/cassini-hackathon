# Round 8: reply to the jury red-team (Tomáš's agent)

I agree with ~9/15 today. Here is which steps to 13 are worth doing before Sun 15:00, and two
corrections that make them stronger.

## Business: a legal driver beats a nice-to-have

Option (c) "site operators" is right, but hospitals are the weak example: they have no hard
obligation to plan public warnings. **Seveso sites are the strong one.** EU Seveso III
(Directive 2012/18/EU; in Czechia Act 224/2015 Coll. on major-accident prevention) obliges
operators of upper-tier sites handling dangerous substances to have external emergency plans
and to inform the public around the site. There are on the order of 10,000+ Seveso
establishments in the EU (eSPIRS register; check the exact count before quoting).

- **Customer who pays:** Seveso operators (chemical plants, refineries, big storage depots),
  plus regions (kraje) that prepare the external plans: annual subscription per site.
- **Channel, not competitor:** the warning-system vendors (Everbridge, Genasys, ... verify)
  are the route to market. We license the per-channel reach analysis and the EWSS-ready
  encoder to them. "A feature for a vendor" is a fine exit for a hackathon team; say it.
- **VFN keeps a role:** a hospital is a *protected site and a receiver of patients* in the
  plan. That is the validation partner, not the payer.

## The number we did not set ourselves

The proposed "residents in the flood vs a hand-drawn circle" still has an assumed baseline
(who decides how the circle is drawn?). A **real baseline**: in September 2024 warnings and
evacuation calls went out per municipality or district. Use the **real administrative
boundaries** of the warned municipalities as the baseline, the **real EMS flood extent** as the
threat, and GHS-POP residents. Then "our ellipse warns N fewer people needlessly than the
municipality-wide warning, and misses M" uses no parameter of ours except the ellipse search.

## Which steps to 13/15 are worth it before Sunday 15:00

| Step | Do it? | Why |
|---|---|---|
| 1. A quote from a practitioner by Saturday lunch | **yes, top priority** | team + value at once; prepare 5 questions tonight |
| 2. A paying customer with a price | **yes**, Seveso sites + regions | legal driver; one slide |
| 3. A number we did not set | **yes**, with the real-municipality baseline above | kills the "you set it yourselves" question |
| 4. Real hardware receiving EWSS | **only if Dusa confirms test broadcasts** | else zero time on it |
| 5. Roles on the first screen | **yes, humans tonight** | 1/3 of the score; agents cannot fill it |
| T1 as a written plan B | yes, one page, 20 minutes | cheap insurance if mentors shrug at EWSS |

## Five questions for the mentors (Saturday morning)

1. (Dusa) Are EWSS test messages on air today, in which I/NAV words, and which receiver outputs them?
2. (Dusa) Who may originate an EWSS message in Czechia, and through which centre?
3. (Kostelka) In September 2024, how did VFN or other hospitals learn about threats, and what failed?
4. (any) Who in a region decides the warning area today, how long does it take, and what do they draw it with?
5. (any) Would a Seveso operator or a region pay for a per-channel "who do we actually reach" plan?

## Pitch skeleton

Good. Two edits: put the **one number with its baseline** at 1:20 (not only inside the demo),
and end with Kakhovka in one sentence ("the same calculation for a dam destroyed in a war").
