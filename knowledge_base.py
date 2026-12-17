"""
Curated Business & Management Mathematics Knowledge Base.
Designed for undergraduate (BBA/BCom) and graduate (MBA) business students and faculty.
"""

from difflib import SequenceMatcher
import re
from typing import Any, Dict, List, Optional, Tuple


TOPICS: List[Dict[str, Any]] = [
    # ------------------------------------------------------------------
    # 1. CALCULUS & OPTIMIZATION
    # ------------------------------------------------------------------
    {
        "id": "derivatives-marginal-analysis",
        "title": "Derivatives & Marginal Analysis",
        "category": "Calculus & Optimization",
        "keywords": [
            "derivative", "derivatives", "differentiation", "marginal cost",
            "marginal revenue", "marginal profit", "rate of change", "calculus",
            "slope", "first derivative"
        ],
        "summary": (
            "Derivatives measure the instantaneous rate of change of one business metric "
            "with respect to another. In management, this translates directly into marginal "
            "analysis—answering: 'What happens to cost, revenue, or profit if we produce or "
            "sell one more unit?'"
        ),
        "domains": ["Managerial Economics", "Pricing Strategy", "Operations Management"],
        "applications": [
            {
                "area": "Profit Maximization (MR = MC)",
                "detail": (
                    "Firms set output where Marginal Revenue equals Marginal Cost (dR/dq = dC/dq). "
                    "Airlines, SaaS companies, and manufacturers use this to avoid overproducing "
                    "units that cost more to deliver than they earn."
                )
            },
            {
                "area": "Dynamic Pricing & Sensitivity",
                "detail": (
                    "E-commerce platforms measure how rapidly sales volume drops when prices rise "
                    "(dQ/dP) to fine-tune promotional discounts without eroding margins."
                )
            },
            {
                "area": "Financial Risk (Option Greeks)",
                "detail": (
                    "Corporate treasuries and investment desks use Delta (first derivative of option "
                    "price with respect to asset price) and Gamma (second derivative) to hedge "
                    "currency and commodity exposure."
                )
            }
        ],
        "mini_case": (
            "A coffee roaster has total cost C(q) = 2,000 + 4q + 0.01q^2 and revenue R(q) = 12q. "
            "Marginal Cost is MC = C'(q) = 4 + 0.02q and Marginal Revenue is MR = 12. Setting "
            "MR = MC gives 4 + 0.02q = 12, so q = 400 bags/week maximizes profit."
        ),
        "careers": ["Pricing Analyst", "Managerial Economist", "Financial Risk Analyst", "Product Manager"],
        "discussion_prompt": (
            "Ask the class: If a software company has near-zero marginal cost (MC ≈ $0) for an "
            "extra user, why doesn't it price its product at $0? How do fixed costs and customer "
            "acquisition cost (CAC) change the decision?"
        )
    },
    {
        "id": "optimization-maxima-minima",
        "title": "Optimization (Maxima, Minima & EOQ)",
        "category": "Calculus & Optimization",
        "keywords": [
            "optimization", "maxima", "minima", "eoq", "economic order quantity",
            "minimize cost", "maximize profit", "second derivative", "critical points",
            "inventory optimization"
        ],
        "summary": (
            "Optimization uses first and second derivatives to find the exact decision point "
            "that maximizes profit, market share, or efficiency—or minimizes total operating "
            "and inventory costs."
        ),
        "domains": ["Supply Chain", "Inventory Management", "Corporate Strategy"],
        "applications": [
            {
                "area": "Economic Order Quantity (EOQ)",
                "detail": (
                    "Retailers and warehouses balance ordering costs (shipping/admin per order) "
                    "against holding costs (storage, insurance, spoilage) by minimizing the total "
                    "inventory cost function."
                )
            },
            {
                "area": "Optimal Ad Spend Allocation",
                "detail": (
                    "Marketing teams model diminishing returns on paid search and social ads, "
                    "finding the budget point where incremental ROI peaks before ad fatigue sets in."
                )
            },
            {
                "area": "Facility & Fleet Capacity",
                "detail": (
                    "Logistics operators optimize delivery truck speeds and batch sizes to minimize "
                    "combined fuel, labor, and late-delivery penalty costs."
                )
            }
        ],
        "mini_case": (
            "A distributor sells D = 10,000 units/year, pays S = $50 per purchase order, and "
            "incurs H = $4/unit/year in holding costs. Minimizing TC(Q) = (D/Q)S + (Q/2)H yields "
            "EOQ = sqrt(2DS/H) = sqrt(2 * 10,000 * 50 / 4) = 500 units per order."
        ),
        "careers": ["Supply Chain Manager", "Operations Research Analyst", "Inventory Planner"],
        "discussion_prompt": (
            "Ask the class: What happens to a company's EOQ if warehouse rent doubles, or if "
            "automated procurement software cuts ordering cost by 80%?"
        )
    },
    {
        "id": "multivariable-calculus-lagrange",
        "title": "Partial Derivatives & Constrained Optimization",
        "category": "Calculus & Optimization",
        "keywords": [
            "partial derivative", "partial derivatives", "multivariable", "lagrange",
            "lagrange multiplier", "cobb douglas", "constrained optimization", "gradient"
        ],
        "summary": (
            "Real business outcomes depend on multiple levers at once—labor, capital, price, "
            "and marketing. Partial derivatives isolate the impact of one lever while holding "
            "others constant, and Lagrange multipliers optimize under strict budget constraints."
        ),
        "domains": ["Operations", "Economics", "Marketing Analytics"],
        "applications": [
            {
                "area": "Cobb-Douglas Production Planning",
                "detail": (
                    "Manufacturers evaluate Marginal Product of Labor (dQ/dL) and Marginal Product "
                    "of Capital (dQ/dK) to decide whether to hire more staff or invest in automation."
                )
            },
            {
                "area": "Budget-Constrained Marketing Mix",
                "detail": (
                    "CMOs use Lagrange multipliers to split a fixed quarterly budget across TV, "
                    "search, and influencer channels so that the last dollar spent on each channel "
                    "yields the same marginal sales."
                )
            },
            {
                "area": "Multi-Product Pricing (Substitutes & Complements)",
                "detail": (
                    "Tech and consumer-goods firms measure cross-price effects (e.g., how lowering "
                    "printer prices boosts ink cartridge demand) to optimize bundle profitability."
                )
            }
        ],
        "mini_case": (
            "A factory's output is Q(L, K) = 10 * L^0.5 * K^0.5 with a $100,000 budget, where "
            "labor costs $50/hr and machine time costs $200/hr. Using Lagrange multipliers, the "
            "optimal mix allocates equal spending ($50,000 each): 1,000 labor hours and 250 machine hours."
        ),
        "careers": ["Chief Operating Officer", "Marketing Mix Analyst", "Corporate Economist"],
        "discussion_prompt": (
            "Ask the class: In a Lagrange multiplier problem, what is the real-world business "
            "meaning of the multiplier lambda? (Hint: It is the shadow price—how much extra "
            "profit $1 of additional budget generates!)"
        )
    },
    {
        "id": "integration-surplus-clv",
        "title": "Integration (Surplus, Cumulative Revenue & CLV)",
        "category": "Calculus & Optimization",
        "keywords": [
            "integral", "integration", "definite integral", "consumer surplus",
            "producer surplus", "area under curve", "continuous cash flow", "gini", "lorenz"
        ],
        "summary": (
            "Integration accumulates continuous rates over time or volume. Businesses use "
            "integrals to compute total revenue from marginal flows, measure pricing power via "
            "consumer surplus, and value continuous cash streams."
        ),
        "domains": ["Pricing & Revenue Management", "Corporate Finance", "Market Strategy"],
        "applications": [
            {
                "area": "Consumer & Producer Surplus",
                "detail": (
                    "Strategists integrate demand curves to see how much extra value customers "
                    "get above the market price—revealing opportunities for tiered pricing, "
                    "versioning, or VIP subscriptions to capture more surplus."
                )
            },
            {
                "area": "Continuous Cash Flow Valuation",
                "detail": (
                    "High-volume businesses (tolls, utilities, cloud platforms) receive revenue "
                    "every second; finance teams integrate discounted cash-flow rates to value "
                    "infrastructure projects."
                )
            },
            {
                "area": "Customer Lifetime Value (CLV) & Churn",
                "detail": (
                    "Subscription businesses integrate retention probability curves over time to "
                    "estimate total expected lifetime revenue per acquired customer."
                )
            }
        ],
        "mini_case": (
            "If a SaaS product's demand curve is P(q) = 100 - 0.5q and the company charges $60 "
            "(selling q = 80 seats), Consumer Surplus is the integral of (100 - 0.5q - 60) from "
            "0 to 80 = $1,600—showing substantial willingness to pay for a higher-tier Enterprise plan."
        ),
        "careers": ["Revenue Management Analyst", "SaaS Finance Lead", "Strategy Consultant"],
        "discussion_prompt": (
            "Ask the class: How do airlines and streaming platforms turn consumer surplus into "
            "company revenue without alienating price-sensitive customers?"
        )
    },
    {
        "id": "elasticity-of-demand",
        "title": "Elasticity of Demand",
        "category": "Calculus & Optimization",
        "keywords": [
            "elasticity", "price elasticity", "demand elasticity", "inelastic",
            "elastic", "cross elasticity", "income elasticity"
        ],
        "summary": (
            "Price elasticity of demand measures the percentage change in quantity demanded "
            "resulting from a 1% change in price. It is the single most practical bridge between "
            "calculus and real-world pricing decisions."
        ),
        "domains": ["Pricing Strategy", "Brand Management", "Retail & E-Commerce"],
        "applications": [
            {
                "area": "Price Increase vs. Discount Decisions",
                "detail": (
                    "If demand is inelastic (|E| < 1), such as essential software or luxury brands, "
                    "raising prices increases total revenue. If elastic (|E| > 1), like commodity "
                    "electronics, targeted discounts can expand revenue."
                )
            },
            {
                "area": "Tax & Tariff Pass-Through",
                "detail": (
                    "CFOs and supply chain leaders use elasticity to estimate how much of a new "
                    "tariff or raw material cost hike can be passed on to buyers vs. absorbed in margins."
                )
            },
            {
                "area": "Promo & Markdown Optimization",
                "detail": (
                    "Grocery and apparel chains calculate item-level elasticity to pick 'loss leaders' "
                    "that drive store traffic while protecting margins on inelastic staples."
                )
            }
        ],
        "mini_case": (
            "A streaming service raises its monthly fee by 10% (from $10 to $11) and loses only "
            "3% of subscribers. Elasticity |E| = 3% / 10% = 0.3 (inelastic). Net revenue rises "
            "by roughly +6.7%—explaining why mature platforms periodically hike subscription prices."
        ),
        "careers": ["Pricing Manager", "Category Manager", "Commercial Strategy Lead"],
        "discussion_prompt": (
            "Ask the class: Why is demand for airline tickets inelastic for business travelers "
            "booking 2 days ahead, but highly elastic for vacationers booking 3 months ahead?"
        )
    },

    # ------------------------------------------------------------------
    # 2. FINANCIAL MATHEMATICS
    # ------------------------------------------------------------------
    {
        "id": "compound-interest-tvm",
        "title": "Compound Interest & Time Value of Money",
        "category": "Financial Mathematics",
        "keywords": [
            "compound interest", "time value of money", "tvm", "present value",
            "future value", "discounting", "compounding", "interest rate", "simple interest"
        ],
        "summary": (
            "The Time Value of Money (TVM) states that a dollar today is worth more than a dollar "
            "tomorrow because it can earn a return. Compounding projects money forward; discounting "
            "brings future cash flows back to today's value."
        ),
        "domains": ["Corporate Finance", "Banking", "Wealth Management", "Real Estate"],
        "applications": [
            {
                "area": "Capital Budgeting & Project Valuation",
                "detail": (
                    "Companies compare investments that pay off over different timelines by "
                    "discounting all future cash flows to their Present Value using the firm's "
                    "cost of capital (WACC)."
                )
            },
            {
                "area": "Debt Structuring & Treasury",
                "detail": (
                    "Banks and corporate treasurers calculate effective annual rates (EAR) to "
                    "compare loans with monthly, quarterly, or continuous compounding."
                )
            },
            {
                "area": "Pension & Retirement Liabilities",
                "detail": (
                    "Actuaries and CFOs discount future employee pension obligations to report "
                    "accurate liabilities on the company's balance sheet."
                )
            }
        ],
        "mini_case": (
            "A supplier offers a choice: receive $100,000 today or $115,000 in 2 years. If your "
            "company can earn 8% annually, the Present Value of $115,000 is 115,000 / (1.08)^2 = "
            "$98,594. Taking the $100,000 today is financially superior."
        ),
        "careers": ["Corporate Treasurer", "Investment Banker", "Financial Planner", "Credit Analyst"],
        "discussion_prompt": (
            "Ask the class: When interest rates rise sharply in the economy, why do high-growth "
            "tech startups (whose profits are 5-10 years away) lose more valuation than mature "
            "dividend-paying companies?"
        )
    },
    {
        "id": "npv-irr",
        "title": "Net Present Value (NPV) & IRR",
        "category": "Financial Mathematics",
        "keywords": [
            "npv", "irr", "net present value", "internal rate of return",
            "capital budgeting", "dcf", "discounted cash flow", "wacc", "payback period"
        ],
        "summary": (
            "NPV sums the discounted value of all future project cash flows minus the upfront "
            "investment; IRR is the discount rate where NPV equals zero. Together, they are the "
            "gold standard for executive go/no-go investment decisions."
        ),
        "domains": ["Corporate Finance", "Private Equity", "Mergers & Acquisitions", "Strategy"],
        "applications": [
            {
                "area": "New Factory, Store, or Product Launches",
                "detail": (
                    "Before committing $10M to open a new fulfillment center or launch a product line, "
                    "finance teams build a 5-year DCF model; projects with NPV > 0 create shareholder value."
                )
            },
            {
                "area": "M&A Valuation",
                "detail": (
                    "Acquirers value target companies by discounting projected free cash flows plus "
                    "terminal value to avoid overpaying in buyouts."
                )
            },
            {
                "area": "Venture Capital & Private Equity Hurdle Rates",
                "detail": (
                    "Funds evaluate deals against a target IRR (e.g., 20-25%+) to ensure returns "
                    "compensate investors for risk and illiquidity."
                )
            }
        ],
        "mini_case": (
            "An automation upgrade costs $200,000 today and saves $85,000/year for 3 years. At a "
            "10% cost of capital, NPV = -200,000 + 85,000/1.1 + 85,000/1.1^2 + 85,000/1.1^3 = "
            "+$11,382 (IRR ≈ 13.2%). Because NPV > 0 and IRR > 10%, management approves it."
        ),
        "careers": ["FP&A Manager", "Investment Banking Associate", "Private Equity Analyst", "CFO"],
        "discussion_prompt": (
            "Ask the class: If Project A has an IRR of 30% on a $10,000 investment and Project B "
            "has an IRR of 18% on a $1,000,000 investment (mutually exclusive), why can relying "
            "solely on IRR mislead management?"
        )
    },
    {
        "id": "annuities-amortization",
        "title": "Annuities, Perpetuities & Loan Amortization",
        "category": "Financial Mathematics",
        "keywords": [
            "annuity", "annuities", "perpetuity", "amortization", "mortgage",
            "loan payment", "emi", "bond pricing", "geometric series", "lease"
        ],
        "summary": (
            "Built on geometric series, annuity and perpetuity formulas value recurring equal "
            "payments—forming the mathematical backbone of loans, commercial leases, bonds, and "
            "company terminal valuations."
        ),
        "domains": ["Commercial Banking", "Real Estate Finance", "Accounting", "Equipment Leasing"],
        "applications": [
            {
                "area": "Commercial Loans & EMI Schedules",
                "detail": (
                    "Banks structure business term loans and mortgages using amortization formulas "
                    "that split each fixed monthly payment into interest expense and principal reduction."
                )
            },
            {
                "area": "Lease vs. Buy Decisions",
                "detail": (
                    "Airlines and logistics firms compare the Present Value of lease annuities "
                    "against purchasing aircraft or trucks outright."
                )
            },
            {
                "area": "Bond Valuation & Perpetuities (Gordon Growth)",
                "detail": (
                    "Fixed-income analysts value corporate bonds as an annuity of coupon payments "
                    "plus a lump-sum face value, and value mature stocks using growing perpetuities."
                )
            }
        ],
        "mini_case": (
            "A restaurant borrows $120,000 at 6% annual interest (0.5%/month) for 5 years (60 months). "
            "Using PMT = P * r / (1 - (1+r)^-n), the monthly payment is $2,319.94. In month 1, "
            "$600 goes to interest and $1,719.94 reduces principal."
        ),
        "careers": ["Commercial Loan Officer", "Real Estate Analyst", "Corporate Accountant"],
        "discussion_prompt": (
            "Ask the class: Why do accounting standards (IFRS 16 / ASC 842) require companies to "
            "calculate the Present Value of future lease payments and put them on the balance sheet?"
        )
    },
    {
        "id": "percentages-ratios-financial-analysis",
        "title": "Percentages, Ratios & Financial Statement Analysis",
        "category": "Financial Mathematics",
        "keywords": [
            "percentage", "percentages", "ratio", "ratios", "markup", "margin",
            "gross margin", "roi", "roe", "current ratio", "financial ratios", "proportions"
        ],
        "summary": (
            "Ratios and percentage analysis standardize raw accounting numbers so managers and "
            "investors can benchmark profitability, liquidity, and efficiency across companies "
            "of completely different sizes."
        ),
        "domains": ["Accounting", "Retail Merchandising", "Corporate Finance", "General Management"],
        "applications": [
            {
                "area": "Markup vs. Gross Margin in Retail",
                "detail": (
                    "Merchandisers distinguish between markup (profit / cost) and gross margin "
                    "(profit / selling price). Confusing the two is a classic and costly pricing error."
                )
            },
            {
                "area": "DuPont ROE Decomposition",
                "detail": (
                    "Executives break Return on Equity into Profit Margin × Asset Turnover × "
                    "Financial Leverage to diagnose whether performance is driven by pricing power, "
                    "operational efficiency, or debt."
                )
            },
            {
                "area": "Liquidity & Solvency Health Checks",
                "detail": (
                    "Lenders monitor Current Ratio, Quick Ratio, and Debt-to-EBITDA covenants to "
                    "ensure a borrower can meet short-term payroll and supplier bills."
                )
            }
        ],
        "mini_case": (
            "A boutique buys a jacket for $60 and sells it for $100. The markup on cost is "
            "(100 - 60)/60 = 66.7%, whereas the gross margin is (100 - 60)/100 = 40%. If the "
            "store offers a '30% off' sale ($70 price), gross margin shrinks to just 14.3%."
        ),
        "careers": ["Financial Controller", "Retail Buyer", "Credit Underwriter", "Management Consultant"],
        "discussion_prompt": (
            "Ask the class: A retailer wants to clear stock with a 20% discount on a product that "
            "has a 40% gross margin. By what percentage must unit sales volume increase just to "
            "earn the exact same total gross profit dollars? (Answer: +100% — volume must double!)"
        )
    },
    {
        "id": "logarithms-exponential-growth",
        "title": "Logarithms & Exponential Growth (CAGR)",
        "category": "Financial Mathematics",
        "keywords": [
            "logarithm", "logarithms", "log", "exponential", "cagr",
            "compound annual growth rate", "doubling time", "rule of 72", "viral growth"
        ],
        "summary": (
            "Exponential functions model compounding revenue, viral user adoption, and asset "
            "depreciation, while logarithms invert them to solve for time horizons, growth rates "
            "(CAGR), and log-linear business relationships."
        ),
        "domains": ["Strategy & Growth", "Venture Capital", "Econometrics", "Finance"],
        "applications": [
            {
                "area": "Compound Annual Growth Rate (CAGR)",
                "detail": (
                    "Boards and investors summarize multi-year revenue or market-size growth into "
                    "a single smoothed annual percentage using exponential roots and logs."
                )
            },
            {
                "area": "Time-to-Target & Doubling Time",
                "detail": (
                    "Founders use logarithms (t = ln(Target/Current) / ln(1+g)) to project how "
                    "many quarters it will take to hit $10M ARR at a given monthly growth rate."
                )
            },
            {
                "area": "Log-Log Elasticity Models & Continuous Returns",
                "detail": (
                    "Quant analysts use natural log returns ln(P_t / P_{t-1}) because they are "
                    "time-additive, and economists run log-log regressions so slope coefficients "
                    "directly equal elasticities."
                )
            }
        ],
        "mini_case": (
            "A startup grows from $2M to $8M in revenue over 4 years. Its CAGR is "
            "(8/2)^(1/4) - 1 = 41.4% per year. To reach $20M at that same pace will take "
            "t = ln(20/8) / ln(1.414) ≈ 2.65 more years."
        ),
        "careers": ["Growth Strategist", "Venture Capital Analyst", "Quantitative Analyst"],
        "discussion_prompt": (
            "Ask the class: Why do investment memos report CAGR instead of the simple arithmetic "
            "average of yearly percentage growth rates?"
        )
    },

    # ------------------------------------------------------------------
    # 3. STATISTICS & BUSINESS ANALYTICS
    # ------------------------------------------------------------------
    {
        "id": "descriptive-statistics",
        "title": "Descriptive Statistics (Mean, Median, Variance & SD)",
        "category": "Statistics & Business Analytics",
        "keywords": [
            "mean", "median", "mode", "standard deviation", "variance", "descriptive statistics",
            "average", "outliers", "percentiles", "quartiles", "skewness", "kpi"
        ],
        "summary": (
            "Descriptive statistics condense millions of transactions into executive KPIs. "
            "Knowing when to use median over mean—and tracking variance/standard deviation—prevents "
            "flawed conclusions driven by outliers or hidden volatility."
        ),
        "domains": ["Business Intelligence", "HR Analytics", "Finance", "Operations"],
        "applications": [
            {
                "area": "Compensation & Customer Spend (Mean vs. Median)",
                "detail": (
                    "HR teams benchmark salaries using medians and percentiles (25th/50th/75th) "
                    "because executive pay skews the mean. Similarly, SaaS and retail teams track "
                    "median order value alongside average order value (AOV)."
                )
            },
            {
                "area": "Investment Volatility & Risk",
                "detail": (
                    "Portfolio managers use standard deviation of returns as the core measure of "
                    "asset risk when computing risk-adjusted performance (Sharpe Ratio)."
                )
            },
            {
                "area": "Supply Chain Delivery Reliability",
                "detail": (
                    "A supplier with a 5-day average lead time and SD = 0.5 days is far better "
                    "than one with a 5-day average and SD = 4 days, which forces expensive safety stock."
                )
            }
        ],
        "mini_case": (
            "An e-commerce store's 10 daily orders are nine $40 orders and one $1,000 corporate "
            "order. The mean is $136, making typical basket size look huge, while the median is "
            "$40—accurately reflecting the typical consumer."
        ),
        "careers": ["Business Analyst", "HR Analytics Specialist", "Portfolio Manager"],
        "discussion_prompt": (
            "Ask the class: If a call center reduces its average wait time from 4 minutes to 3 "
            "minutes, why might customer satisfaction still drop if the 95th percentile wait time "
            "jumped to 18 minutes?"
        )
    },
    {
        "id": "probability-expected-value",
        "title": "Probability & Expected Value",
        "category": "Statistics & Business Analytics",
        "keywords": [
            "probability", "expected value", "emv", "risk", "uncertainty",
            "conditional probability", "insurance", "pricing risk"
        ],
        "summary": (
            "Probability quantifies business uncertainty, while Expected Value (EV) weights each "
            "possible financial outcome by its likelihood—allowing managers to make rational bets "
            "under risk."
        ),
        "domains": ["Insurance & Actuarial", "Sales Management", "Venture Capital", "Risk Management"],
        "applications": [
            {
                "area": "Sales Pipeline Forecasting",
                "detail": (
                    "CRM platforms (Salesforce, HubSpot) weight each deal by its stage probability "
                    "(e.g., 20% discovery, 60% proposal, 85% negotiation) to forecast quarterly revenue."
                )
            },
            {
                "area": "Insurance & Extended Warranty Pricing",
                "detail": (
                    "Insurers and electronics retailers price premiums above the expected claim "
                    "payout (Probability of failure × Cost of replacement) to cover overhead and profit."
                )
            },
            {
                "area": "Credit Default & Loan Loss Reserves",
                "detail": (
                    "Banks calculate Expected Credit Loss = Probability of Default (PD) × Loss Given "
                    "Default (LGD) × Exposure at Default (EAD) to set loan interest rates."
                )
            }
        ],
        "mini_case": (
            "A software vendor pitches a $200,000 enterprise contract with a 35% chance of closing, "
            "and a $60,000 deal with an 80% chance. Expected values are $70,000 and $48,000, "
            "giving a weighted pipeline of $118,000 for quarterly staffing plans."
        ),
        "careers": ["Actuary", "Sales Operations Manager", "Credit Risk Officer", "Strategy Manager"],
        "discussion_prompt": (
            "Ask the class: A startup can take a safe $100,000 contract or a 50/50 bet that pays "
            "$300,000 or $0 (EV = $150,000). When should a rational CEO reject the higher expected "
            "value option?"
        )
    },
    {
        "id": "bayes-theorem",
        "title": "Bayes' Theorem",
        "category": "Statistics & Business Analytics",
        "keywords": [
            "bayes", "bayes theorem", "bayesian", "posterior", "prior",
            "conditional probability", "fraud detection", "spam", "updating beliefs"
        ],
        "summary": (
            "Bayes' Theorem provides a formal rule for updating the probability of a business "
            "hypothesis as new evidence arrives—such as test-market results, fraud alerts, or "
            "early A/B test data."
        ),
        "domains": ["FinTech & Fraud Detection", "Marketing Research", "Tech & Product Analytics"],
        "applications": [
            {
                "area": "Credit Card Fraud Detection",
                "detail": (
                    "Payment networks combine the base rate of fraud (prior) with transaction signals "
                    "(foreign IP, unusual merchant) to calculate the posterior probability that a "
                    "swipe is fraudulent before declining a legitimate customer."
                )
            },
            {
                "area": "Market Research & Focus Group Valuation",
                "detail": (
                    "Before a national product launch, brand managers update their initial probability "
                    "of success based on the track record of a test-market survey."
                )
            },
            {
                "area": "Bayesian A/B Testing & Hiring",
                "detail": (
                    "Digital product teams estimate the exact probability that Checkout Design B "
                    "beats Design A, and HR analytics updates candidate fit estimates after structured "
                    "assessments."
                )
            }
        ],
        "mini_case": (
            "Only 1% of credit card transactions are fraudulent. A detector catches 95% of real "
            "fraud but falsely flags 5% of legitimate purchases. By Bayes' Theorem, if a transaction "
            "is flagged, the true chance of fraud is (0.95*0.01) / (0.95*0.01 + 0.05*0.99) ≈ 16.1%—"
            "explaining why banks send an SMS verification instead of immediately canceling the card."
        ),
        "careers": ["Fraud Analytics Manager", "Data Scientist", "Market Research Director"],
        "discussion_prompt": (
            "Ask the class: Why do managers often fall for the 'base-rate fallacy' when a vendor "
            "claims their AI screening tool is '95% accurate'?"
        )
    },
    {
        "id": "normal-distribution-zscores",
        "title": "Normal Distribution & Z-Scores (Six Sigma)",
        "category": "Statistics & Business Analytics",
        "keywords": [
            "normal distribution", "bell curve", "z-score", "z score", "six sigma",
            "safety stock", "value at risk", "var", "gaussian", "service level"
        ],
        "summary": (
            "The Normal (bell-curve) distribution models natural variation in demand, manufacturing "
            "tolerances, and asset returns. Z-scores let managers set service levels, quality "
            "targets, and worst-case risk buffers."
        ),
        "domains": ["Quality Management", "Supply Chain", "Financial Risk Management"],
        "applications": [
            {
                "area": "Inventory Safety Stock & Service Levels",
                "detail": (
                    "Supply chain planners set Safety Stock = Z × σ_demand × sqrt(Lead Time). "
                    "Choosing a 95% in-stock target uses Z = 1.65; jumping to 99% uses Z = 2.33, "
                    "quantifying the exact cost of higher reliability."
                )
            },
            {
                "area": "Six Sigma Quality Control",
                "detail": (
                    "Manufacturers like Toyota, GE, and semiconductor fabs monitor process variation "
                    "to keep defect rates under 3.4 defects per million opportunities."
                )
            },
            {
                "area": "Value at Risk (VaR) in Banking",
                "detail": (
                    "Risk desks estimate the 95% or 99% worst-case daily trading loss using Z-scores "
                    "and portfolio standard deviation to meet regulatory capital requirements."
                )
            }
        ],
        "mini_case": (
            "Weekly demand for a laptop model averages 200 units with SD = 30 units (1-week lead "
            "time). For a 95% service level (Z = 1.645), the warehouse holds 1.645 × 30 ≈ 50 units "
            "of safety stock, reordering whenever inventory hits 250 units."
        ),
        "careers": ["Six Sigma Black Belt", "Supply Chain Planner", "Market Risk Manager"],
        "discussion_prompt": (
            "Ask the class: Why did assuming normally distributed returns cause major losses "
            "during the 2008 financial crisis? (Hint: Fat tails / extreme events happen more often "
            "in markets than a bell curve predicts.)"
        )
    },
    {
        "id": "poisson-exponential-distributions",
        "title": "Poisson & Exponential Distributions",
        "category": "Statistics & Business Analytics",
        "keywords": [
            "poisson", "poisson distribution", "exponential distribution", "arrival rate",
            "call center", "customer arrivals", "binomial", "probability distribution"
        ],
        "summary": (
            "The Poisson distribution counts how many random independent events occur in a fixed "
            "interval (e.g., customer arrivals per hour), while the Exponential distribution models "
            "the time between consecutive events."
        ),
        "domains": ["Operations & Service Management", "E-Commerce", "Insurance"],
        "applications": [
            {
                "area": "Call Center & Retail Staffing",
                "detail": (
                    "Managers model incoming support calls or store walk-ins per 15-minute block "
                    "using Poisson rates (λ) to schedule enough agents during peak hours without "
                    "overstaffing slow shifts."
                )
            },
            {
                "area": "Cloud Infrastructure & Website Traffic",
                "detail": (
                    "E-commerce platforms predict checkout spikes per second during Black Friday "
                    "to provision auto-scaling server capacity."
                )
            },
            {
                "area": "Warranty Claims & Equipment Maintenance",
                "detail": (
                    "Manufacturers model machine breakdowns per month (Poisson) and time-between-"
                    "failures (Exponential) to schedule preventive maintenance and spare-parts inventory."
                )
            }
        ],
        "mini_case": (
            "A bank branch averages λ = 6 customers every 15 minutes. Using the Poisson formula, "
            "there is a 15.1% probability that 9 or more customers arrive in a single 15-minute "
            "window—justifying a cross-trained float teller during lunch hours."
        ),
        "careers": ["Workforce Management Analyst", "Operations Manager", "Reliability Engineer"],
        "discussion_prompt": (
            "Ask the class: When would a Poisson model break down for a retail store? (e.g., bus "
            "tours arriving in groups, or coordinated flash sales violating independence.)"
        )
    },
    {
        "id": "hypothesis-testing-pvalues",
        "title": "Hypothesis Testing & P-Values (A/B Testing)",
        "category": "Statistics & Business Analytics",
        "keywords": [
            "hypothesis testing", "p-value", "p value", "t-test", "t test", "a/b testing",
            "ab testing", "statistical significance", "confidence interval", "anova", "chi square"
        ],
        "summary": (
            "Hypothesis testing separates genuine business improvements from random noise. It "
            "prevents companies from rolling out expensive campaigns or product changes based on "
            "lucky fluctuations."
        ),
        "domains": ["Digital Marketing", "Product Management", "Operations Quality", "HR"],
        "applications": [
            {
                "area": "Website & App A/B Testing",
                "detail": (
                    "Companies like Amazon, Netflix, and Booking.com run thousands of controlled "
                    "experiments (testing button colors, pricing tiers, onboarding flows) and only "
                    "ship changes with statistically significant conversion lift (e.g., p < 0.05)."
                )
            },
            {
                "area": "Marketing Campaign Incrementality",
                "detail": (
                    "Brands compare test regions receiving ads against control regions (t-tests / "
                    "geo-lift tests) to verify whether ad spend actually drove incremental sales."
                )
            },
            {
                "area": "Supplier & Process Audits",
                "detail": (
                    "Operations teams use hypothesis tests and ANOVA to check whether a cheaper "
                    "supplier has a significantly higher defect rate before switching contracts."
                )
            }
        ],
        "mini_case": (
            "An e-commerce team tests a new one-click checkout on 5,000 visitors (3.6% conversion) "
            "against 5,000 control visitors (3.0% conversion). A two-proportion z-test yields "
            "p = 0.047 (< 0.05), confirming the +0.6% lift is unlikely to be random luck."
        ),
        "careers": ["Growth Product Manager", "Conversion Rate Optimization Lead", "Marketing Scientist"],
        "discussion_prompt": (
            "Ask the class: What is the difference between 'statistically significant' and "
            "'business significant'? If a test with 10 million users shows a 0.01% lift (p = 0.001) "
            "but costs $500,000 to maintain, should you launch it?"
        )
    },
    {
        "id": "linear-multiple-regression",
        "title": "Linear & Multiple Regression",
        "category": "Statistics & Business Analytics",
        "keywords": [
            "regression", "linear regression", "multiple regression", "r squared", "r-squared",
            "ols", "least squares", "logistic regression", "predictive modeling", "econometrics"
        ],
        "summary": (
            "Regression quantifies how multiple business drivers (price, ad spend, seasonality, "
            "store size) jointly predict an outcome like sales, churn, or credit default."
        ),
        "domains": ["Marketing Analytics", "Real Estate", "Finance", "HR & People Analytics"],
        "applications": [
            {
                "area": "Marketing Mix Modeling (MMM)",
                "detail": (
                    "Consumer brands regress weekly sales on TV, digital, price discounts, and "
                    "competitor promotions to estimate the true ROI of every marketing dollar."
                )
            },
            {
                "area": "Real Estate & Retail Site Selection",
                "detail": (
                    "Chains like Starbucks or Target predict a proposed store's annual revenue "
                    "using foot traffic, neighborhood income, parking availability, and nearby rivals."
                )
            },
            {
                "area": "Logistic Regression for Credit & Churn",
                "detail": (
                    "Banks and telecoms use logistic regression to predict the probability (0 to 1) "
                    "that a loan applicant will default or a subscriber will cancel next month."
                )
            }
        ],
        "mini_case": (
            "A regional retailer fits Sales($k) = 50 + 4.2(DigitalAd$k) - 8.5(PriceIndex) with "
            "R^2 = 0.84. Holding price constant, every extra $1,000 in digital ads is associated "
            "with $4,200 in incremental sales—giving a clear starting point for budget planning."
        ),
        "careers": ["Business Analytics Manager", "Data Scientist", "Econometrician", "Real Estate Analyst"],
        "discussion_prompt": (
            "Ask the class: If a regression shows a strong positive slope between umbrella sales "
            "and taxi rides, should a taxi company give away free umbrellas? How do omitted "
            "variables distort business regressions?"
        )
    },
    {
        "id": "correlation-covariance-portfolio",
        "title": "Correlation, Covariance & Portfolio Diversification",
        "category": "Statistics & Business Analytics",
        "keywords": [
            "correlation", "covariance", "diversification", "portfolio", "beta", "capm",
            "modern portfolio theory", "markowitz", "causation"
        ],
        "summary": (
            "Covariance and correlation measure how two variables move together. In finance and "
            "corporate strategy, combining imperfectly correlated assets or business lines reduces "
            "overall risk without sacrificing expected returns."
        ),
        "domains": ["Investment Management", "Corporate Strategy", "Treasury & Risk"],
        "applications": [
            {
                "area": "Modern Portfolio Theory (Diversification)",
                "detail": (
                    "Asset managers pair equities with bonds, gold, or international markets that "
                    "have low or negative correlation to smooth out portfolio volatility."
                )
            },
            {
                "area": "CAPM Beta & Cost of Equity",
                "detail": (
                    "Corporate finance teams calculate a stock's Beta = Cov(R_stock, R_market) / "
                    "Var(R_market) to determine the required return for valuing acquisitions and projects."
                )
            },
            {
                "area": "Corporate Business-Unit Diversification",
                "detail": (
                    "Conglomerates and consumer brands balance counter-cyclical product lines "
                    "(e.g., selling both winter gear and summer apparel) to stabilize year-round cash flow."
                )
            }
        ],
        "mini_case": (
            "Stock A and Stock B each have 20% annual volatility. If they are perfectly correlated "
            "(r = +1), a 50/50 portfolio still has 20% volatility. If they are uncorrelated (r = 0), "
            "portfolio volatility drops to 14.1%—a 'free lunch' in risk reduction."
        ),
        "careers": ["Portfolio Manager", "Corporate Finance Analyst", "Chief Risk Officer"],
        "discussion_prompt": (
            "Ask the class: Why do correlations between global stocks often spike toward +1 during "
            "a severe market crash, right when investors need diversification the most?"
        )
    },
    {
        "id": "time-series-forecasting",
        "title": "Time Series & Demand Forecasting",
        "category": "Statistics & Business Analytics",
        "keywords": [
            "time series", "forecasting", "moving average", "exponential smoothing",
            "seasonality", "arima", "trend", "demand planning"
        ],
        "summary": (
            "Time series methods decompose historical business data into trend, seasonality, "
            "cycles, and noise to forecast future demand, cash flows, and staffing needs."
        ),
        "domains": ["Demand Planning", "Retail Operations", "FP&A", "Hospitality"],
        "applications": [
            {
                "area": "Retail & CPG Inventory Planning",
                "detail": (
                    "Supermarkets and apparel brands use seasonal indices and exponential smoothing "
                    "to stock up accurately before holiday peaks without getting stuck with clearance inventory."
                )
            },
            {
                "area": "FP&A Cash Flow & Revenue Forecasting",
                "detail": (
                    "Finance teams project monthly recurring revenue, working capital swings, and "
                    "quarterly guidance for boards and Wall Street."
                )
            },
            {
                "area": "Hospitality & Airline Revenue Management",
                "detail": (
                    "Hotels forecast occupancy curves by day-of-week and season to set dynamic room "
                    "rates months in advance."
                )
            }
        ],
        "mini_case": (
            "An ice-cream chain sees Q3 sales are consistently 1.45× the annual quarterly average "
            "while Q1 is 0.60×. Applying seasonal indices to its growing trend line prevents Q3 "
            "stockouts and avoids over-hiring staff in Q1."
        ),
        "careers": ["Demand Planner", "FP&A Analyst", "Revenue Management Manager"],
        "discussion_prompt": (
            "Ask the class: How did COVID-19 break automated time-series forecasting models in "
            "2020-2021, and how should managers combine statistical forecasts with human judgment?"
        )
    },

    # ------------------------------------------------------------------
    # 4. LINEAR ALGEBRA & OPERATIONS RESEARCH
    # ------------------------------------------------------------------
    {
        "id": "matrices-linear-equations",
        "title": "Matrices & Systems of Linear Equations",
        "category": "Linear Algebra & Operations Research",
        "keywords": [
            "matrix", "matrices", "linear algebra", "linear equations", "vectors",
            "determinant", "inverse matrix", "eigenvalue", "leontief", "input output", "pca"
        ],
        "summary": (
            "Matrices organize multi-dimensional business data—products, warehouses, cost centers, "
            "and customer segments—into structured grids so managers and ERP systems can solve "
            "thousands of interdependent equations in a single step. For faculty, it bridges abstract "
            "row-column algebra directly to SAP material planning, cost accounting, and AI recommendation engines."
        ),
        "domains": ["Supply Chain & MRP", "Management Accounting", "Data Science & Recommendations", "Logistics"],
        "applications": [
            {
                "area": "Bill of Materials (BOM) & MRP",
                "detail": (
                    "Automakers and electronics manufacturers multiply a parts-requirement matrix by a "
                    "production-demand vector inside ERP systems (like SAP) to instantly compute exact "
                    "quantities of screws, chips, steel, and sub-assemblies needed across factories."
                ),
                "deep_dive": {
                    "real_companies": [
                        {
                            "name": "Tata Motors & Maruti Suzuki",
                            "how_they_use_it": "Each car variant has a Bill of Materials (BOM) row of 3,000+ components. When dealers submit monthly demand across variants, SAP S/4HANA multiplies the BOM matrix by the demand vector to trigger exact supplier purchase orders."
                        },
                        {
                            "name": "Apple / Foxconn",
                            "how_they_use_it": "For iPhone assembly across models and storage tiers, operations teams use multi-level BOM matrices to calculate shared chip, display, and battery requirements weeks ahead of launch."
                        }
                    ],
                    "math_model": "BOM Matrix (M_parts×products) × Production Plan Vector (d_products×1) = Total Raw Material Vector (r_parts×1)",
                    "worked_example": (
                        "Suppose an Indian EV scooter maker builds Model A (1 battery, 2 motors, 4 kg aluminium) and Model B (2 batteries, 2 motors, 6 kg aluminium). "
                        "For a monthly target of [100 Model A, 50 Model B]: Batteries = 1(100)+2(50) = 200 units; Motors = 2(100)+2(50) = 300 units; Aluminium = 4(100)+6(50) = 700 kg. "
                        "If batteries cost ₹18,000 each, procurement immediately budgets ₹36,00,000 without manual recounting."
                    ),
                    "teacher_tip": "Draw the 3×2 BOM table on the board first and ask students to multiply it by a 2×1 order column. Emphasize that 'columns of Matrix A must match rows of Vector B'—otherwise you'd be multiplying batteries by scooters!",
                    "classroom_question": "Ask the class: If a supplier delays battery delivery by 2 weeks, how does the operations manager use this matrix to decide whether to shift production toward Model A or Model B?"
                }
            },
            {
                "area": "Reciprocal Cost Allocation in Accounting",
                "detail": (
                    "When IT supports HR and HR supports IT, managerial accountants solve a system "
                    "of linear equations (matrix inversion) to allocate shared overhead fairly across "
                    "revenue-generating divisions."
                ),
                "deep_dive": {
                    "real_companies": [
                        {
                            "name": "Infosys & TCS (Shared Services)",
                            "how_they_use_it": "Internal IT, HR, and Facilities teams serve both each other and client-facing business units. Cost accountants solve simultaneous linear equations to charge true overhead back to BFSI, Retail, and Healthcare verticals."
                        },
                        {
                            "name": "HDFC Bank",
                            "how_they_use_it": "Central Treasury, Risk, and IT Operations support Retail Banking and Corporate Banking while consuming each other's services; reciprocal matrix allocation ensures accurate branch and product profitability."
                        }
                    ],
                    "math_model": "(I − A) · x = c  ⇒  x = (I − A)⁻¹ · c   (Reciprocal Service Cost System)",
                    "worked_example": (
                        "IT has direct costs of ₹10 lakh and spends 20% of its time supporting HR; HR has direct costs of ₹6 lakh and spends 10% supporting IT. "
                        "Solving IT = 10 + 0.10·HR and HR = 6 + 0.20·IT via 2×2 matrix inversion gives IT = ₹10.82 lakh and HR = ₹8.16 lakh total allocated cost."
                    ),
                    "teacher_tip": "Show why the naive 'step-down' method ignores mutual services, whereas matrix inversion solves the circular loop cleanly in Excel using MINVERSE and MMULT.",
                    "classroom_question": "Ask the class: Why would a division head care whether corporate HQ uses the direct method vs. the matrix reciprocal method to allocate IT overhead?"
                }
            },
            {
                "area": "Recommendation Engines & Customer Segmentation",
                "detail": (
                    "Netflix, Spotify, and Amazon use matrix factorization (SVD) on user-item rating "
                    "matrices to personalize product recommendations and boost basket size."
                ),
                "deep_dive": {
                    "real_companies": [
                        {
                            "name": "Netflix & JioCinema",
                            "how_they_use_it": "Viewer watch-history is stored as a massive sparse Users × Shows matrix. Matrix factorization uncovers hidden preference factors (genre, language, pacing) to predict what each subscriber will watch next."
                        },
                        {
                            "name": "Amazon & Flipkart",
                            "how_they_use_it": "Co-purchase matrices track how often items appear together in carts, powering 'Frequently Bought Together' bundles that lift average order value."
                        }
                    ],
                    "math_model": "Rating Matrix R_(m×n) ≈ User Matrix U_(m×k) × Item Matrix Vᵀ_(k×n)  (Low-Rank Matrix Factorization)",
                    "worked_example": (
                        "A matrix of 10,000 customers × 5,000 SKUs has 50 million cells, mostly empty. Factoring it into two smaller matrices with k = 20 latent traits reduces storage by 99% and predicts missing ratings in milliseconds."
                    ),
                    "teacher_tip": "Ask students to picture an Excel sheet with 1,000 customers as rows and 500 products as columns—almost every cell is blank, and matrices help fill in the blanks.",
                    "classroom_question": "Ask the class: How does a recommendation matrix turn a 'one-time buyer' on Flipkart into a repeat customer?"
                }
            }
        ],
        "mini_case": (
            "An Indian furniture manufacturer builds Chairs (4 legs, 1 seat, 0 tops) and Tables (4 legs, 0 seats, 1 top). "
            "Step 1 (BOM Matrix A, 3×2): Rows = [Legs, Seats, Tops], Columns = [Chair, Table] → [[4, 4], [1, 0], [0, 1]]. "
            "Step 2 (Order Vector x, 2×1): [150 Chairs, 40 Tables]. "
            "Step 3 (Multiply A·x): Legs = 4(150)+4(40) = 760; Seats = 1(150)+0(40) = 150; Tops = 0(150)+1(40) = 40. "
            "Managerial Decision: Procurement orders 760 legs, 150 seats, and 40 tops in one calculation—zero stockouts and zero excess inventory."
        ),
        "careers": ["Operations Analyst", "Cost Accountant", "Machine Learning Product Analyst"],
        "discussion_prompt": (
            "Ask the class: Why is matrix math the engine behind almost every spreadsheet model, "
            "ERP system (like SAP), and modern AI tool used in corporations?"
        )
    },
    {
        "id": "linear-programming",
        "title": "Linear Programming & Simplex Optimization",
        "category": "Linear Algebra & Operations Research",
        "keywords": [
            "linear programming", "lp", "simplex", "solver", "constraints",
            "resource allocation", "operations research", "integer programming", "product mix"
        ],
        "summary": (
            "Linear Programming (LP) finds the mathematically best way to allocate scarce resources "
            "(machine hours, budget, staff, raw materials) to maximize profit or minimize cost "
            "subject to business constraints."
        ),
        "domains": ["Operations Management", "Supply Chain & Logistics", "Finance", "Marketing"],
        "applications": [
            {
                "area": "Optimal Product Mix in Manufacturing",
                "detail": (
                    "Factories use LP (often in Excel Solver or Python) to decide how many units "
                    "of each SKU to produce given limited labor hours, raw materials, and machine capacity."
                )
            },
            {
                "area": "Transportation & Logistics Routing",
                "detail": (
                    "UPS, FedEx, and Amazon solve massive linear/integer programs daily to route "
                    "packages from warehouses to distribution hubs at minimum fuel and labor cost."
                )
            },
            {
                "area": "Workforce Scheduling & Media Buying",
                "detail": (
                    "Airlines schedule pilots/cabin crews under strict union and safety constraints, "
                    "while ad agencies allocate budgets across channels to maximize reach under frequency caps."
                )
            }
        ],
        "mini_case": (
            "A bakery earns $4 profit per cake (2 hrs baking, 1 hr decorating) and $3 per pie "
            "(1 hr baking, 1 hr decorating), with 100 baking hours and 70 decorating hours available. "
            "LP finds the corner-point optimum: 30 cakes and 40 pies, yielding the maximum $240 profit."
        ),
        "careers": ["Operations Research Analyst", "Supply Chain Optimization Lead", "Logistics Planner"],
        "discussion_prompt": (
            "Ask the class: In an Excel Solver Sensitivity Report, what does a 'Shadow Price' of "
            "$15 on oven hours tell a bakery manager about hiring overtime staff or renting another oven?"
        )
    },
    {
        "id": "graph-theory-networks-cpm",
        "title": "Graph Theory, Networks & Project Scheduling (CPM/PERT)",
        "category": "Linear Algebra & Operations Research",
        "keywords": [
            "graph theory", "network", "networks", "shortest path", "cpm", "pert",
            "critical path", "project management", "routing", "nodes", "edges"
        ],
        "summary": (
            "Graph theory models relationships as nodes and edges—powering delivery routing, "
            "supply-chain resilience, social-network marketing, and Critical Path project management."
        ),
        "domains": ["Project Management", "Logistics", "Tech Platforms", "Risk & Compliance"],
        "applications": [
            {
                "area": "Critical Path Method (CPM / PERT)",
                "detail": (
                    "Construction firms, product launches, and ERP rollouts map task dependencies "
                    "as directed graphs to identify the 'critical path'—tasks where even a 1-day "
                    "delay pushes back the entire launch date."
                )
            },
            {
                "area": "Last-Mile Delivery & Supply Chain Networks",
                "detail": (
                    "Ride-sharing (Uber) and logistics companies run shortest-path and max-flow "
                    "algorithms to minimize transit time and detect single-point-of-failure bottlenecks."
                )
            },
            {
                "area": "Influencer Marketing & Fraud Rings",
                "detail": (
                    "Brands use network centrality to find high-leverage influencers, while banks "
                    "use graph analytics to uncover hidden money-laundering rings."
                )
            }
        ],
        "mini_case": (
            "In a product launch, 'Legal Approval' (10 days) and 'Packaging Design' (6 days) run "
            "in parallel before 'Printing' (5 days). Legal → Printing (15 days) is the critical "
            "path; paying extra to speed up Packaging by 2 days saves zero days on the launch date."
        ),
        "careers": ["Project Manager (PMP)", "Supply Chain Network Designer", "Fraud Investigator"],
        "discussion_prompt": (
            "Ask the class: When a project falls behind schedule, why does 'crashing' (adding budget "
            "to) a non-critical task waste money?"
        )
    },
    {
        "id": "queuing-theory",
        "title": "Queuing Theory (Waiting-Line Models)",
        "category": "Linear Algebra & Operations Research",
        "keywords": [
            "queuing", "queueing", "queuing theory", "waiting line", "wait time",
            "littles law", "little's law", "bottleneck", "service capacity", "m/m/1"
        ],
        "summary": (
            "Queuing theory balances the cost of adding service capacity (more cashiers, agents, "
            "or servers) against the cost of making customers wait (abandoned carts, lost loyalty)."
        ),
        "domains": ["Service Operations", "Retail", "Healthcare Management", "Tech Ops"],
        "applications": [
            {
                "area": "Single-Queue vs. Multi-Queue Design",
                "detail": (
                    "Airports, banks, and Trader Joe's use a single serpentine line feeding multiple "
                    "servers because queuing math proves it slashes wait-time variance and eliminates "
                    "the frustration of picking the 'slow lane'."
                )
            },
            {
                "area": "Little's Law (L = λW) in Operations",
                "detail": (
                    "Manufacturing plants, restaurants, and agile software teams use Little's Law "
                    "(Work-in-Progress = Throughput × Cycle Time) to diagnose bottlenecks and speed up delivery."
                )
            },
            {
                "area": "Call Center & Drive-Thru Staffing",
                "detail": (
                    "Fast-food chains and customer-support centers compute Erlang-C formulas to "
                    "guarantee 80% of calls are answered within 20 seconds at minimum payroll cost."
                )
            }
        ],
        "mini_case": (
            "A coffee shop serves customers at μ = 30/hour. When arrivals hit λ = 27/hour (90% "
            "utilization), average wait time explodes to 18 minutes. Adding a second barista drops "
            "wait times to under 1 minute—preventing walk-outs during the morning rush."
        ),
        "careers": ["Service Operations Manager", "Retail Operations Lead", "Hospital Administrator"],
        "discussion_prompt": (
            "Ask the class: Why is running a hospital ER, call center, or factory at 98% "
            "utilization usually a disaster for customer wait times?"
        )
    },
    {
        "id": "markov-chains",
        "title": "Markov Chains & Transition Matrices",
        "category": "Linear Algebra & Operations Research",
        "keywords": [
            "markov", "markov chain", "markov chains", "transition matrix", "steady state",
            "brand switching", "churn", "credit migration", "attribution"
        ],
        "summary": (
            "Markov chains model systems that move between states with fixed probabilities—letting "
            "managers forecast long-run market share, customer retention, and credit risk migration."
        ),
        "domains": ["Marketing Strategy", "Credit Risk", "Subscription Analytics"],
        "applications": [
            {
                "area": "Brand Switching & Long-Run Market Share",
                "detail": (
                    "Consumer goods firms build transition matrices (e.g., % of Brand A buyers who "
                    "stay vs. switch to Brand B next month) to forecast equilibrium market share."
                )
            },
            {
                "area": "Multi-Touch Marketing Attribution",
                "detail": (
                    "Digital marketers model a customer's journey (Search → Social → Email → Buy) "
                    "as a Markov chain and measure each channel's 'removal effect' to divide ad credit fairly."
                )
            },
            {
                "area": "Credit Rating Migration & Delinquency",
                "detail": (
                    "Banks track the probability that 'Current' loans transition to '30-days late', "
                    "'90-days late', or 'Default' to forecast future bad-debt write-offs."
                )
            }
        ],
        "mini_case": (
            "Telecom A retains 85% of customers each year (losing 15% to Telecom B), while "
            "Telecom B retains 75% (losing 25% to A). Regardless of starting market share, the "
            "steady-state equilibrium settles at 25/(15+25) = 62.5% for A and 37.5% for B."
        ),
        "careers": ["CRM & Retention Manager", "Credit Risk Modeler", "Marketing Attribution Analyst"],
        "discussion_prompt": (
            "Ask the class: According to Markov math, is it usually more valuable to improve "
            "customer retention by 5% or boost acquisition from competitors by 5%?"
        )
    },

    # ------------------------------------------------------------------
    # 5. DECISION SCIENCE & GAME THEORY
    # ------------------------------------------------------------------
    {
        "id": "breakeven-linear-functions",
        "title": "Break-Even Analysis & Cost-Volume-Profit (CVP)",
        "category": "Decision Science & Game Theory",
        "keywords": [
            "break even", "breakeven", "break-even", "cvp", "cost volume profit",
            "linear function", "fixed cost", "variable cost", "contribution margin", "algebra"
        ],
        "summary": (
            "Using simple linear equations for Revenue and Total Cost, Break-Even Analysis "
            "calculates the exact sales volume needed to cover all fixed and variable costs "
            "before a business earns its first dollar of profit."
        ),
        "domains": ["Entrepreneurship", "Managerial Accounting", "Product Strategy"],
        "applications": [
            {
                "area": "Startup Viability & Pitch Decks",
                "detail": (
                    "Founders and investors check how many units, subscribers, or restaurant covers "
                    "per month are required to stop burning cash."
                )
            },
            {
                "area": "Make vs. Buy & Automation Trade-Offs",
                "detail": (
                    "Operations leaders compare a high-fixed-cost / low-variable-cost automated "
                    "plant against outsourcing (low fixed, higher variable) by finding the crossover volume."
                )
            },
            {
                "area": "Event & Campaign ROI Thresholds",
                "detail": (
                    "Marketing managers calculate how many extra sales a $50,000 trade-show booth "
                    "must generate—given unit contribution margin—to pay for itself."
                )
            }
        ],
        "mini_case": (
            "A specialty gym has $24,000/month in fixed rent and payroll. Memberships are $80/month "
            "with $20/month in variable costs (contribution margin = $60). Break-even volume is "
            "24,000 / 60 = 400 active members."
        ),
        "careers": ["Entrepreneur", "Management Accountant", "Business Unit Director"],
        "discussion_prompt": (
            "Ask the class: Why do airlines and hotels (high fixed costs, tiny variable costs) "
            "slash prices aggressively right before departure or check-in, whereas a grocery store "
            "rarely cuts prices by 70%?"
        )
    },
    {
        "id": "decision-trees",
        "title": "Decision Trees & Sequential Decision Analysis",
        "category": "Decision Science & Game Theory",
        "keywords": [
            "decision tree", "decision trees", "decision analysis", "emv", "evpi",
            "expected value of perfect information", "real options", "payoff table"
        ],
        "summary": (
            "Decision trees map multi-stage managerial choices, uncertain market outcomes, and "
            "financial payoffs visually—using 'folding back' (expected monetary value) to pick "
            "the optimal strategy and value market research."
        ),
        "domains": ["Corporate Strategy", "Pharma & R&D", "Oil & Energy", "Legal Settlements"],
        "applications": [
            {
                "area": "Phased R&D & Drug Development",
                "detail": (
                    "Pharmaceutical companies evaluate Phase I, II, and III clinical trials as "
                    "staged decision trees with the option to abandon failing drugs early."
                )
            },
            {
                "area": "Valuing Market Research (EVPI / EVSI)",
                "detail": (
                    "Executives compute the Expected Value of Perfect Information to know the "
                    "maximum fee worth paying a consulting firm before entering a new country."
                )
            },
            {
                "area": "Litigation & Settlement Strategy",
                "detail": (
                    "Corporate counsel and CFOs map trial win probabilities, legal fees, and "
                    "damage awards to decide whether to settle a lawsuit out of court."
                )
            }
        ],
        "mini_case": (
            "Launching a new snack nationally yields +$10M if it hits (40% chance) or -$4M if it "
            "flops (60% chance): EMV = 0.4(10M) + 0.6(-4M) = +$1.6M. Knowing with certainty "
            "beforehand avoids the -$4M loss 60% of the time, so EVPI = 0.6 × $4M = $2.4M max "
            "worth paying for perfect market intel."
        ),
        "careers": ["Management Consultant", "Corporate Strategy VP", "R&D Portfolio Manager"],
        "discussion_prompt": (
            "Ask the class: Why is having the flexibility to start with a small pilot store and "
            "expand later (a 'real option') often more valuable than committing to a massive launch upfront?"
        )
    },
    {
        "id": "game-theory-nash",
        "title": "Game Theory & Nash Equilibrium",
        "category": "Decision Science & Game Theory",
        "keywords": [
            "game theory", "nash equilibrium", "prisoners dilemma", "prisoner's dilemma",
            "payoff matrix", "auction", "auctions", "oligopoly", "negotiation", "dominant strategy"
        ],
        "summary": (
            "Game theory analyzes strategic interactions where your company's best move depends "
            "on how competitors, suppliers, or buyers will react—preventing destructive price wars "
            "and guiding high-stakes negotiations."
        ),
        "domains": ["Competitive Strategy", "Procurement & Auctions", "Pricing", "Negotiations"],
        "applications": [
            {
                "area": "Avoiding Price Wars (Prisoner's Dilemma)",
                "detail": (
                    "In oligopolies (Coca-Cola vs. Pepsi, Boeing vs. Airbus, telecoms), cutting "
                    "prices seems tempting individually, but if rivals match immediately, both "
                    "firms end up with lower profits and the same market share."
                )
            },
            {
                "area": "Digital Ad Auctions & Procurement Bidding",
                "detail": (
                    "Google Ads, Meta, and government spectrum auctions are built directly on "
                    "game-theoretic mechanism design (second-price / Vickrey-Clarke-Groves auctions) "
                    "to encourage truthful bidding."
                )
            },
            {
                "area": "Market Entry & Credible Commitments",
                "detail": (
                    "Incumbents invest in excess capacity or long-term loyalty contracts to signal "
                    "credibly to potential entrants that a price war would make entry unprofitable."
                )
            }
        ],
        "mini_case": (
            "Two rival coffee chains can price at High ($5) or Low ($3). If both price High, each "
            "earns $100k; if one undercuts, it earns $130k while the rival earns $20k; if both "
            "cut, each earns $50k. 'Low' is the dominant strategy (Nash Equilibrium = $50k each), "
            "explaining why smart competitors differentiate on quality and loyalty instead of price."
        ),
        "careers": ["Chief Strategy Officer", "Pricing & Auction Economist", "M&A Negotiator"],
        "discussion_prompt": (
            "Ask the class: How do 'Price Match Guarantees' actually help retailers sustain HIGHER "
            "prices rather than lower prices, according to game theory?"
        )
    },
    {
        "id": "combinatorics-permutations",
        "title": "Combinatorics, Permutations & Combinations",
        "category": "Decision Science & Game Theory",
        "keywords": [
            "combinatorics", "permutation", "permutations", "combination", "combinations",
            "factorial", "counting", "bundling", "sku", "portfolio combinations"
        ],
        "summary": (
            "Combinatorics counts possible arrangements and selections—helping managers evaluate "
            "product customization complexity, bundle options, A/B multivariate tests, and supply-chain "
            "configurations."
        ),
        "domains": ["Product Management", "Operations & Manufacturing", "Marketing", "Cybersecurity"],
        "applications": [
            {
                "area": "Managing SKU & Customization Explosion",
                "detail": (
                    "Automakers and fast-food chains calculate total product combinations "
                    "(colors × trims × engines) to prevent inventory complexity from overwhelming "
                    "warehouses and assembly lines."
                )
            },
            {
                "area": "Product Bundling & Menu Engineering",
                "detail": (
                    "Software and telecom companies evaluate combinations of features and add-ons "
                    "to design 3 clean Good/Better/Best pricing tiers."
                )
            },
            {
                "area": "Multivariate Marketing Experiments",
                "detail": (
                    "Testing 4 headlines × 3 images × 3 call-to-action buttons creates 36 combinations—"
                    "helping marketers see whether they have enough website traffic to test all variants."
                )
            }
        ],
        "mini_case": (
            "A shoe brand offers 5 models, 6 colors, 10 sizes, and 2 widths: 5 × 6 × 10 × 2 = 600 "
            "unique SKUs to forecast and stock. Trimming 2 unpopular colors cuts SKU complexity by "
            "33% (200 fewer SKUs), freeing up major working capital."
        ),
        "careers": ["Merchandising Planner", "Product Operations Manager", "Supply Chain Analyst"],
        "discussion_prompt": (
            "Ask the class: Why did Henry Ford famously say customers could have 'any color so long "
            "as it is black,' and how do modern companies like Dell or Nike balance customization "
            "against combinatorial inventory costs?"
        )
    }
]


STOPWORDS = {
    'by', 'on', 'at', 'it', 'do', 'we', 'our', 'their', 'this', 'that', 'model', 'models', 'indian', 'india', 'companies', 'company',
    "where", "is", "are", "in", "real", "life", "business", "management", "used",
    "use", "using", "how", "what", "why", "the", "a", "an", "of", "for", "to",
    "and", "or", "with", "about", "tell", "me", "explain", "topic", "math",
    "maths", "mathematics", "give", "examples", "example", "application",
    "applications", "work", "works", "can", "you", "students", "degree", "does"
}


def _normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s\-/']", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text


def _extract_meaningful_tokens(text: str) -> List[str]:
    norm = _normalize(text)
    return [tok for tok in norm.split() if tok not in STOPWORDS and len(tok) > 1]


def get_all_topics_grouped() -> Dict[str, List[Dict[str, str]]]:
    """Return all topics grouped by syllabus category for the sidebar explorer."""
    grouped: Dict[str, List[Dict[str, str]]] = {}
    for t in TOPICS:
        cat = t["category"]
        grouped.setdefault(cat, []).append({
            "id": t["id"],
            "title": t["title"],
            "category": cat,
        })
    return grouped


def get_topic_by_id(topic_id: str) -> Optional[Dict[str, Any]]:
    for t in TOPICS:
        if t["id"] == topic_id:
            return t
    return None


def find_best_topic(query: str) -> Tuple[Optional[Dict[str, Any]], float, List[Dict[str, str]]]:
    """
    Match a student's query against the curated Business Math knowledge base.
    Returns (best_topic_or_None, confidence_score_0_to_1, top_suggestions).
    """
    norm_query = _normalize(query)
    if not norm_query:
        return None, 0.0, []

    tokens = _extract_meaningful_tokens(norm_query)
    cleaned_query = " ".join(tokens) if tokens else norm_query

    scored: List[Tuple[float, Dict[str, Any]]] = []

    for topic in TOPICS:
        score = 0.0
        title_norm = _normalize(topic["title"])

        # 1. Exact ID or title match
        if norm_query == topic["id"] or norm_query == title_norm or cleaned_query == title_norm:
            score = 1.0
        else:
            # 2. Exact keyword / phrase containment
            for kw in topic["keywords"]:
                kw_norm = _normalize(kw)
                if kw_norm == cleaned_query or kw_norm == norm_query:
                    score = max(score, 0.98)
                elif re.search(rf"\b{re.escape(kw_norm)}\b", norm_query):
                    # Longer phrase matches deserve higher confidence
                    bonus = 0.06 if " " in kw_norm else 0.0
                    score = max(score, 0.88 + bonus)

            # 3. Token overlap with title + keywords
            topic_tokens = set(_extract_meaningful_tokens(topic["title"]))
            for kw in topic["keywords"]:
                topic_tokens.update(_extract_meaningful_tokens(kw))

            if tokens and topic_tokens:
                overlap = len(set(tokens) & topic_tokens) / len(set(tokens))
                score = max(score, overlap * 0.82)

            # 4. Fuzzy similarity against title and keywords (handles typos)
            best_fuzzy = SequenceMatcher(None, cleaned_query, title_norm).ratio()
            for kw in topic["keywords"]:
                kw_norm = _normalize(kw)
                ratio = SequenceMatcher(None, cleaned_query, kw_norm).ratio()
                if ratio > best_fuzzy:
                    best_fuzzy = ratio
            # Typo tolerance per word. In a short query (1-2 words) one near-match
            # is enough; in a longer question most of its words must match, so a
            # single look-alike word ("model" ~ "mode") cannot claim the topic.
            single_kws = [_normalize(kw) for kw in topic["keywords"] if " " not in _normalize(kw)]
            long_toks = [tok for tok in tokens if len(tok) >= 4]
            tok_best = []
            for tok in long_toks:
                tok_best.append(max((SequenceMatcher(None, tok, kw).ratio() for kw in single_kws), default=0.0))
            if tok_best:
                if len(tokens) <= 2:
                    best_fuzzy = max(best_fuzzy, max(tok_best))
                else:
                    hits = sum(1 for r in tok_best if r >= 0.85)
                    covered = hits / len(set(tokens))
                    if covered >= 0.6:
                        best_fuzzy = max(best_fuzzy, 0.78 + 0.2 * covered)

            if best_fuzzy >= 0.78:
                score = max(score, best_fuzzy * 0.9)

        scored.append((score, topic))

    scored.sort(key=lambda item: item[0], reverse=True)
    best_score, best_topic = scored[0]

    suggestions = [
        {"id": t["id"], "title": t["title"], "category": t["category"]}
        for _, t in scored[:4]
    ]

    if best_score >= 0.62:
        return best_topic, round(best_score, 3), suggestions[1:4]
    return None, round(best_score, 3), suggestions[:4]
