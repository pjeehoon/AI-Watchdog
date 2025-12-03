# AI-Watchdog

An AI-powered monitoring and automation platform that works on any website using vision AI.

## Vision

Create a universal "AI Agent as a Service" that can:
- Monitor any website for user-defined conditions
- Send notifications when conditions are met
- Optionally automate actions on behalf of users

**Key Differentiator**: Works on ANY website using AI vision, no site-specific integrations needed.

## Product Spectrum

| Level | Action | Legal Risk | User Experience |
|-------|--------|------------|-----------------|
| **Notify** | Alert user | Very Low | "House listed matching your criteria" |
| **Assist** | Pre-fill, user confirms | Low | "Flight dropped to $300 - click to book" |
| **Automate** | Act on behalf | Higher | "Booked when price hit $300" |

## Target Market Segments

| Segment | Notification | Automation | Competition | Opportunity |
|---------|--------------|------------|-------------|-------------|
| Real Estate | Safe | Not practical | Zillow, Redfin | Custom criteria AI can understand |
| Flight/Hotel | Safe | Gray area | Hopper, Google Flights | Works on any airline site |
| E-commerce | Safe | Gray area | Honey, CamelCamelCamel | Universal, not just Amazon |
| Concert/Sports tickets | Safe | Illegal (BOTS Act) | Few | Notification only |
| Restaurant reservations | Safe | ToS issues | Resy, OpenTable | Hard-to-get reservations |
| Public facilities | Safe | Gray area | Few competitors | Underserved market |

## Target Customer

Anyone who:
- Is willing to pay for convenience
- Cannot build automation themselves
- Needs to act fast when conditions are met (high-demand reservations, limited stock, price drops)

## Use Cases

### Reservations
- Tennis courts, golf courses, camping sites
- Restaurant reservations (hard-to-get places)
- Concert/event tickets (notification only)

### E-commerce
- Price drop alerts on any website
- Restock notifications for limited items
- Conditional purchasing (buy when price < X)

### Real Estate
- New listing alerts matching criteria
- Price reduction notifications
- Open house scheduling

### Travel
- Flight price monitoring across all airlines
- Hotel deal alerts
- Package deal notifications

## Technical Architecture (Proposed)

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   User Input    │     │   AI Monitor    │     │     Action      │
│                 │     │                 │     │                 │
│ - Target URL    │────▶│ - Vision AI     │────▶│ - Notification  │
│ - Condition     │     │ - Page Analysis │     │ - Pre-fill      │
│ - Action type   │     │ - Change Detect │     │ - Auto-execute  │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

### Core Components

1. **Natural Language Condition Parser**
   - User describes condition in plain language
   - AI translates to monitoring rules

2. **Universal Web Monitor**
   - Headless browser with AI vision
   - Understands any website without custom code
   - Detects relevant changes

3. **Action Engine**
   - Notification (email, SMS, push)
   - Form pre-fill with one-click confirm
   - Full automation (user credentials stored securely)

## Legal Considerations

| Use Case | Status |
|----------|--------|
| Monitoring and notification | Generally legal |
| Automation for personal use | Gray area, usually OK |
| Reselling reservations/tickets | Illegal in many jurisdictions |
| Violating website ToS | Can result in bans |

### Recommended Approach
- Start with **notification-only** (safest)
- Add automation as **opt-in** feature
- Clear ToS that users are responsible for their usage
- Focus on underserved markets with less legal scrutiny

## Business Model Options

### B2C SaaS
- Monthly subscription per user
- Tiered by number of monitors
- Premium for automation features

### B2B / Enterprise
- Sell to clubs, organizations
- They manage their members' reservations
- White-label option

### Vertical Focus
- Start with one segment (e.g., public facility reservations)
- Expand to other verticals

## MVP Roadmap

### Phase 1: Notification MVP
- [ ] User defines watch target (URL + condition in natural language)
- [ ] AI monitors page periodically
- [ ] Sends notification when condition met
- [ ] User acts manually

### Phase 2: Assisted Actions
- [ ] Pre-fill forms based on user profile
- [ ] One-click confirmation
- [ ] Mobile app for quick action

### Phase 3: Full Automation
- [ ] Secure credential storage
- [ ] Automated action execution
- [ ] Audit trail and confirmation

## Origin

This project idea originated from [AutoReservation](../AutoReservation/), a tennis court reservation automation system. The realization that the same AI-powered approach could work on any website led to this broader vision.

## Open Questions

1. How to handle anti-bot measures reliably?
2. Pricing strategy - per monitor, per action, or flat rate?
3. Which vertical to focus on first?
4. Build mobile app or web-first?
5. How to ensure reliability for time-critical reservations?
