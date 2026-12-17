"""
Student-friendly specific real-world company examples explicitly tied to each math theory.
Used to enrich offline library responses in STERLING IQ.
"""

STUDENT_SPOTLIGHTS = {
    "derivatives-marginal-analysis": {
        "theory": "Profit Maximization Rule: MR = MC (dR/dq = dC/dq)",
        "company_example": (
            "Delta Air Lines applies Marginal Revenue = Marginal Cost (dR/dq = dC/dq) when pricing "
            "the last empty seats on a flight. Because the plane is already flying, the marginal cost "
            "of one extra passenger is tiny (~$35 in fuel and snacks). As long as a last-minute ticket "
            "sells above $35 (MR > MC), that seat adds pure profit."
        ),
    },
    "optimization-maxima-minima": {
        "theory": "Economic Order Quantity (EOQ): Q* = √(2DS / H)",
        "company_example": (
            "Walmart applies the EOQ minimum-cost calculus formula Q* = √(2DS / H) across its "
            "regional distribution centers. Ordering too rarely increases warehouse holding cost (H), "
            "while ordering too often spikes trucking/setup cost (S)—EOQ pinpoints the exact restock "
            "batch size where total inventory cost hits its lowest point."
        ),
    },
    "multivariable-calculus-lagrange": {
        "theory": "Lagrange Multiplier Constrained Optimization: ∇f = λ∇g",
        "company_example": (
            "Procter & Gamble (P&G) uses constrained optimization with Lagrange multipliers to split "
            "a fixed $50M product-launch budget across TV, Instagram, and retail displays. Partial "
            "derivatives equalize the marginal sales lift per extra dollar spent across every channel."
        ),
    },
    "integration-surplus-clv": {
        "theory": "Definite Integral of Continuous Value: ∫ f(t) dt",
        "company_example": (
            "Spotify calculates Customer Lifetime Value (CLV) by integrating a subscriber's monthly "
            "revenue times their retention decay curve over time (∫ R(t)·e^(-kt) dt). This tells "
            "Spotify the exact maximum it can spend on student promos and still earn a profit."
        ),
    },
    "elasticity-of-demand": {
        "theory": "Price Elasticity of Demand: Ed = (%ΔQ / %ΔP) = (dQ/dP)·(P/Q)",
        "company_example": (
            "Apple knows iPhone demand is relatively inelastic (|Ed| < 1) because loyal users rarely "
            "switch ecosystems—so a 5% price increase boosts total revenue. By contrast, Uber Eats "
            "delivery fees face elastic demand (|Ed| > 1), where a small hike quickly pushes students "
            "to pick up food themselves."
        ),
    },
    "compound-interest-tvm": {
        "theory": "Compound Growth Formula: FV = PV · (1 + r/n)^(nt)",
        "company_example": (
            "Berkshire Hathaway (Warren Buffett) built its fortune on compounding FV = PV(1 + r)^t: "
            "reinvesting earnings at ~20% annually rather than paying dividends turned a modest textile "
            "company into a $900B+ conglomerate because returns kept earning returns year after year."
        ),
    },
    "npv-irr": {
        "theory": "Net Present Value: NPV = Σ [CF_t / (1 + r)^t] − Initial Cost",
        "company_example": (
            "Tesla evaluates building a new Gigafactory using NPV: it discounts 15 years of projected "
            "EV factory cash flows back to today at its cost of capital (r). Only if discounted future "
            "cash flows beat the multi-billion-dollar upfront build cost (NPV > 0) does the factory get greenlit."
        ),
    },
    "annuities-amortization": {
        "theory": "Present Value of an Annuity: PV = PMT · [1 − (1 + r)^(-n)] / r",
        "company_example": (
            "Toyota Financial Services uses the annuity amortization formula to turn a $30,000 car "
            "price into an exact 60-month student loan payment. Early monthly payments mostly cover "
            "interest on the high balance, while later payments rapidly pay down the car principal."
        ),
    },
    "percentages-ratios-financial-analysis": {
        "theory": "DuPont ROE Identity: ROE = Profit Margin × Asset Turnover × Leverage",
        "company_example": (
            "Costco uses the DuPont ratio breakdown to thrive on razor-thin ~2.5% net profit margins: "
            "because its inventory turns over so fast (high Asset Turnover), its Return on Equity "
            "matches luxury brands that charge 10× higher markups."
        ),
    },
    "logarithms-exponential-growth": {
        "theory": "Compound Annual Growth Rate: CAGR = (Ending / Beginning)^(1/n) − 1",
        "company_example": (
            "NVIDIA and Wall Street analysts use CAGR and log-scale charts to compare multi-year "
            "revenue surges smoothly. Logarithms turn explosive exponential curves into straight lines "
            "so investors can spot whether growth is truly accelerating or slowing down."
        ),
    },
    "descriptive-statistics": {
        "theory": "Mean (μ), Median, & Standard Deviation (σ = √[Σ(x − μ)² / N])",
        "company_example": (
            "Amazon tracks both Median and Standard Deviation (σ) of package delivery times—not just "
            "the average. A 2-day average with high σ means many packages arrive 5 days late, so "
            "shrinking σ is what makes Prime delivery feel reliably fast."
        ),
    },
    "probability-expected-value": {
        "theory": "Expected Value: E(X) = Σ [x_i · P(x_i)]",
        "company_example": (
            "GEICO prices student auto insurance directly with Expected Value: if a driver group has "
            "a 4% chance of a $10,000 claim, the expected payout is E(X) = 0.04 × $10,000 = $400/year, "
            "so GEICO sets the premium above $400 to cover operating costs and profit."
        ),
    },
    "bayes-theorem": {
        "theory": "Bayes' Theorem: P(A|B) = [P(B|A) · P(A)] / P(B)",
        "company_example": (
            "Visa and Mastercard run Bayesian updating on every card swipe: starting from a tiny prior "
            "fraud probability P(Fraud) = 0.1%, if a card suddenly buys electronics overseas at 3 AM "
            "(new evidence B), Bayes' Theorem instantly updates P(Fraud | B) above 85% and texts you."
        ),
    },
    "normal-distribution-zscores": {
        "theory": "Z-Score Standardization: Z = (X − μ) / σ (Six Sigma Quality)",
        "company_example": (
            "Motorola and Toyota popularized Six Sigma using the Normal distribution: by keeping "
            "manufacturing tolerances within ±6σ of the mean, defect rates drop to just 3.4 parts per "
            "million—ensuring nearly every phone or car part fits perfectly."
        ),
    },
    "poisson-exponential-distributions": {
        "theory": "Poisson Arrival Law: P(X = k) = (λ^k · e^(-λ)) / k!",
        "company_example": (
            "Starbucks models morning rush customers using the Poisson distribution with average "
            "arrival rate λ (e.g., 18 mobile orders per 10 minutes). This tells store managers the "
            "exact probability of a 25-order spike so they schedule enough baristas."
        ),
    },
    "hypothesis-testing-pvalues": {
        "theory": "Null Hypothesis Significance Test (H₀ vs. H₁, reject if p < 0.05)",
        "company_example": (
            "Netflix runs A/B hypothesis tests on show thumbnail artwork. If a new thumbnail lifts "
            "clicks by 3% with p = 0.01 (below the 0.05 threshold), Netflix rejects random chance (H₀) "
            "and rolls out the winning artwork to millions of viewers."
        ),
    },
    "linear-multiple-regression": {
        "theory": "Ordinary Least Squares (OLS) Regression: Y = β₀ + β₁X₁ + β₂X₂ + ε",
        "company_example": (
            "Zillow's 'Zestimate' home-price engine uses multiple regression: it estimates price (Y) "
            "from square footage (X₁), bedrooms (X₂), school rating (X₃), and recent neighborhood "
            "sales by fitting coefficients (β) that minimize squared prediction errors."
        ),
    },
    "correlation-covariance-portfolio": {
        "theory": "Modern Portfolio Theory: σ²_p = w₁²σ₁² + w₂²σ₂² + 2w₁w₂Cov(R₁, R₂)",
        "company_example": (
            "Vanguard applies Markowitz portfolio covariance theory in its Target-Date funds: combining "
            "stocks with low-correlation bonds (low or negative Cov) cuts overall portfolio risk "
            "without sacrificing long-term expected return."
        ),
    },
    "time-series-forecasting": {
        "theory": "Time-Series Decomposition: Y_t = Trend_t + Seasonality_t + Noise_t",
        "company_example": (
            "Zara decomposes weekly store sales into long-term fashion trend plus holiday seasonality "
            "so it can manufacture small batches just in time—avoiding massive end-of-season markdowns."
        ),
    },
    "matrices-linear-equations": {
        "theory": "Linear Systems & Matrix Multiplication: A·x = b",
        "company_example": (
            "Tata Motors & Maruti Suzuki use Bill-of-Materials (BOM) matrices inside SAP ERP to translate "
            "monthly dealer demand into exact part orders across thousands of suppliers; Netflix & Amazon "
            "use matrix factorization on customer-item grids for recommendations; and Google's original "
            "PageRank solved an eigenvector matrix equation across the entire web."
        ),
    },
    "linear-programming": {
        "theory": "Linear Programming: Maximize cᵀx subject to Ax ≤ b, x ≥ 0",
        "company_example": (
            "FedEx uses linear programming every night to route millions of packages across hubs and "
            "cargo planes—minimizing fuel and delay cost while respecting plane weight, crew hours, "
            "and overnight delivery constraints."
        ),
    },
    "graph-theory-networks-cpm": {
        "theory": "Shortest Path & Critical Path Method (CPM) on Directed Graphs G = (V, E)",
        "company_example": (
            "Uber Maps models city streets as a weighted graph (intersections = nodes, live traffic "
            "times = edge weights) and runs shortest-path graph algorithms to pick the fastest driver "
            "and route in milliseconds."
        ),
    },
    "queuing-theory": {
        "theory": "Little's Law & M/M/c Queues: L = λ · W",
        "company_example": (
            "Disney Parks uses Little's Law (L = λW) and multi-server queuing theory to predict ride "
            "wait times and manage Lightning Lanes—balancing arrival rate (λ) against ride throughput "
            "so queues don't overwhelm the park."
        ),
    },
    "markov-chains": {
        "theory": "Markov Transition Matrix: π_(t+1) = π_t · P",
        "company_example": (
            "Telecom brands like T-Mobile use Markov transition matrices to forecast customer churn: "
            "knowing the probability a customer moves from 'Active' to 'At-Risk' to 'Cancelled' each "
            "month lets them intervene before steady-state revenue drops."
        ),
    },
    "breakeven-linear-functions": {
        "theory": "Break-Even Quantity: Q_BE = Fixed Costs / (Price − Variable Cost)",
        "company_example": (
            "Before launching a new café or franchise, McDonald's franchisees calculate Q_BE = F/(P−V): "
            "if monthly rent and staff cost $30,000 and each meal earns $5 contribution margin, the "
            "store must sell 6,000 meals/month just to break even before earning its first dollar of profit."
        ),
    },
    "decision-trees": {
        "theory": "Expected Monetary Value (EMV) Rollback across Sequential Nodes",
        "company_example": (
            "Pfizer uses multi-stage decision trees for drug R&D: each clinical trial phase (Phase I, "
            "II, III) branches into 'Pass' or 'Fail' with known probabilities and costs, letting "
            "executives roll back Expected Monetary Value before committing $500M+."
        ),
    },
    "game-theory-nash": {
        "theory": "Nash Equilibrium: Neither player gains by unilaterally changing strategy",
        "company_example": (
            "Coca-Cola and Pepsi play a classic Prisoner's Dilemma in Super Bowl advertising: both "
            "would save millions if neither ran ads, yet if one stays silent the rival steals market "
            "share—so 'Both Advertise' becomes their stable Nash Equilibrium."
        ),
    },
    "combinatorics-permutations": {
        "theory": "Combinations C(n, r) = n! / [r!(n−r)!] & Permutations P(n, r)",
        "company_example": (
            "Subway and Chipotle use combinatorics to design modular menus: just 12 fresh ingredients "
            "combined via C(n, r) create thousands of personalized bowls without forcing kitchens to "
            "stock thousands of separate items."
        ),
    },
}
