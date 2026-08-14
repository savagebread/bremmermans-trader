# Bremmerman's Trader



> Transformer based AI has ushered in a new era for data analysis, lets use some shit from the 60's anyway. 



I enjoy looking at charts for a total of about 10 minutes before I want to gouge my eyes out, I do not enjoy the emotion of swing trades, riding volatility and ripping profit from small intra-day movements. I find it both too stressful, and too slow to calculate, develop a strategy, etc. for multiple tickers. 
We know it's far more efficient to have a machine read this data, and make a judgment based on mathematics and averages that it can determine in nanoseconds.



### Case for Genetic Algorithms

![Extended Evolutionary Algorithms with Stagnation-Based Extinction Protocol](https://www.mdpi.com/applsci/applsci-11-03461/article_deploy/html/images/applsci-11-03461-g001-550.jpg)

Typical math based trading bots have caveats. It is remarkably faster, but it cannot *introspect*. It cannot innately improve and discern what it needs to improve without that logic being first in place.

This is where genetic algorithms come in. If we can introduce fitness criteria for what are good and bad specimens, trades, etc. It will eventually adjust for the best in timeframe.

![xrpgraph](img/XRP_USD.png)

<div>

## Backtesting outside of frame to validate against over adaptation (overfitting)

This eliminates numerous man hours hunting down strategies. This can can function as a module to test and analyze a ticker, and then compare it across time frames it is not trained on to verify that this strategy is effective. One issue we must be aware of is overfitting, or rewarding for unrealistic scenarios for the sake of bumping the numbers up. Sure, it looks cool to see a million dollars be printed from $2,000 in simulation, but if we're to write a bot so we don't have to worry about trading, it needs to be *realistic*. 

![forward test results](img/results-example.png)

> As we can see here, this specimen has shown to be relatively resilient across multiple time frames. You'll notice that 2025 had a very high return, this is because it was trained on this data, so can be argued overfit. Likewise 24-26 compounded to nearly 1.4 million dollars off a $2,000 budget. This is where you observed over fitting, but when you put it into reference to the rest of the time frame, you have a more realistic, and fairly decent expected result in real world trading.



## Missing the point - where math doesn't tell the whole picture (WIP)

A fundamental part of trading is human psychology. This is believed to first be established by Honma Munehisa, a rice trader in feudal Japan who coined the idea that markets are ruled by human emotion. Fear, rage, greed, etc. The things that shift these emotions are things such as earnings calls, global economic data, interest rates, weather, conquest, war, famine, death, etc. It could be argued emotions can be a more powerful force than company productivity in the stock market.

2018 Ushered in the new age of AI - the stochastic parrot - not yet capable of reasoning, but almost!
Ultimately, it does something really useful once we harness agentic capabilities, it finally reasons, and gathers data, and forms opinions on them. This is huge, as now the machine can assess the emotional triggers mentioned before.

If you hand a trading a ledger to an agentic system, and ask it to compare the new cycle dates to your wins and losses, it will give something a little like this: 

> your -28.3% loss on Nov, 9 2023 was on an earnings day
> your 15% loss on Apr 20, 2020 was during sector liquidation

Now, if we have the agentic system prepepare outlooks based on varying timescales, we can create another layer of awareness for the trading algorithm that mitigates or boosts losses and wins.

- Historical trends (year long/company long outlook)
- Macro (Month/week/ytd)
- Micro (on the day)
- Real time (twitter, social media feeds, news feeds, trading feeds, telegram, etc. arguably the most complicated of this idea, and maybe a project in and of itself.)



# References

https://en.wikipedia.org/wiki/Genetic_algorithm - Wikipedia Genetic Algorithm

https://academic.oup.com/mind/article/LIX/236/433/986238?login=false - Turing "Imitation Game"

https://newsarchive.berkeley.edu/news/media/releases/96legacy/releases.96/14319.html - Hans Bremmerman - Creator of Genetic Algorithms - Eulogy

https://medium.com/@algodeltadev/the-story-behind-japanese-candlesticks-how-a-rice-trader-changed-trading-forever-8b70efa7364a - Honma Munehisa