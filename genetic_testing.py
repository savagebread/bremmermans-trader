import json
import os
import random
import csv
from pprint import pprint
import pandas as pd
from math import log, tanh
import numpy as np
import config
import math
import matplotlib.pyplot as plt

def clamp(value, minimum, maximum):
    return max(minimum, min(value, maximum))

GA_RANGES = {
    #"periods": {"sma":(2,200), "rsi":(3,30), "macd_fast":(3,26), "macd_slow":(12,50),
    #            "macd_signal":(3,15), "atr":(3,30), "bb":(5,50), "volume":(5,50)},

           "id":(999999999999999999,9999999999999999999), "ret_1d_strong":(0.5,5.0), "ret_3d_strong":(0.5,5.0),
           "ret_3d_mild":(0.3,3.0), "ret_5d_mild":(0.3,3.0), "ema_deviation":(0.5,10.0),
           "rsi_ob_uptrend":(65,80), "rsi_bull_uptrend":(45,65), "rsi_osc_uptrend":(30,50),
           "rsi_os_uptrend":(20,40), "rsi_ob_downtrend":(50,70), "rsi_bear_downtrend":(35,55),
           "rsi_osc_downtrend":(20,40), "rsi_os_downtrend":(10,30), "rsi_ob_range":(60,80),
           "rsi_bull_range":(45,65), "rsi_osc_range":(35,55), "rsi_os_range":(20,40),
           "bb_touch_upper":(85,99), "bb_approach_upper":(70,90), "bb_touch_lower":(1,15),
           "bb_approach_lower":(10,30), "bb_bw_squeeze":(-80,-30), "bb_bw_surge":(30,80),
           "vol_high":(0.8,2.0), "vol_neutral":(0.5,1.0),
           "atr_high":(1.0,5.0), "atr_low":(0.2,1.5),
           "strong_buy":(1.5,5.0), "buy":(0.5,3.0), "strong_sell":(-5.0,-1.5), "sell":(-2.0,-0.5)
}

def generate_chromosome():
    indicator_range = {}
    for gene, (low, high) in GA_RANGES.items():
        if (type(GA_RANGES[gene][0])) is int:
            indicator_range[gene] = random.randrange(low, high)
        elif (type(GA_RANGES[gene][0])) is float:
            indicator_range[gene] = round(random.uniform(low, high),2)
    return dict(indicator_range)

def mutate(child):
    child_items = list(child.items())
    mutant_value = 0
    for item, value in child_items:
        mutate_chance = random.randint(1,config.mutation_range) # mutate on the number 6
        if mutate_chance == 6:
            if (type(GA_RANGES[item][0])) is int:
                mutant_value = random.randrange(GA_RANGES[item][0],GA_RANGES[item][1])
            elif (type(GA_RANGES[item][0])) is float:
                mutant_value = random.uniform(GA_RANGES[item][0],GA_RANGES[item][1])
                mutant_value = round(mutant_value,2)

            #print(f'Mutated {item} {child[item]} to {mutant_value}')
            child[item] = mutant_value
    child['id'] = random.randrange(999999999999999999,9999999999999999999)
    return child

'''def compute_fitness(win_count,loss_count,total_win_amount,total_loss_amount,total_trades,profit, win_rate):
    profit_scale = config.profit_scale
    gross_wins = total_win_amount
    gross_losses = abs(total_loss_amount)

    if gross_losses == 0:
        profit_factor = 3.0 if gross_wins > 0 else 1.0
    else:
        profit_factor = gross_wins / gross_losses

    # Signed, bounded components from -1 to +1.
    # PF 1 is neutral; PF 3 reaches the positive cap.
    pf_component = clamp(
        log(max(profit_factor, 1e-12)) / log(3.0),
        -1.0,
        1.0,
    )
    profit_component = tanh(profit / profit_scale)
    win_rate_component = clamp(
        (win_rate - 50.0) / 50.0,
        -1.0,
        1.0,
    )

    return 100.0 * (
        0.60 * profit_component
        + 0.30 * pf_component
        + 0.10 * win_rate_component
    )'''

def compute_fitness(win_count, loss_count, total_win_amount, total_loss_amount, total_trades, profit, win_rate):
    # --- Profit Factor Component ---
    gross_wins = total_win_amount
    gross_losses = abs(total_loss_amount)

    if gross_losses == 0:
        profit_factor = 3.0 if gross_wins > 0 else 1.0
    else:
        profit_factor = gross_wins / gross_losses

    pf_component = clamp(
        math.log(max(profit_factor, 1e-12)) / math.log(3.0),
        -1.0,
        1.0,
    )

    # --- Profit Component (LOG SCALED) ---
    # Use a target profit (e.g., 20,000) as the reference point.
    # Profit of 20k = +1.0 score. Profit of 2k = -1.0 score.
    target_profit = config.profit_scale
    profit_component = clamp(
        math.log(max(profit, 1e-12)) / math.log(max(target_profit, 1e-12)),
        -1.0,
        1.0,
    )

    # --- Win Rate Component ---
    win_rate_component = clamp(
        (win_rate - 50.0) / 50.0,
        -1.0,
        1.0,
    )

    # --- P/L Per Trade Component (NEW) ---
    # Rewards specimens that extract edge efficiently, not just "trade less"
    pl_per_trade = profit / total_trades if total_trades > 0 else 0
    baseline_pl_per_trade = 10.0
    pl_per_trade_component = clamp(
        (pl_per_trade - baseline_pl_per_trade) / 50.0,
        -1.0,
        1.0,
    )

    # --- Final Score ---
    return 100.0 * (
        0.55 * profit_component      # Higher weight on total profit
        + 0.20 * pf_component       # PF is still important, but secondary
        + 0.15 * win_rate_component # WR is now a minor factor
        + 0.10 * pl_per_trade_component # NEW: Rewards frequency/edge extraction
    )


def fitness_evaluation(trial_file,generation,symbol, max_population):
    #print("Fitness Score Evaluation Beginning")
    # check the generation file referencing by ID to grab the thresholds and breed them
    generation_file = ""
    if generation == 0:
        # default to genesis
        generation_file = "populations/genesis.json"
    else:
        generation_file = f"populations/generations/{config.timeframe_file_name}-{symbol}/generation-{generation}.json"

    new_generation_file = f"populations/generations/{config.timeframe_file_name}-{symbol}/generation-{generation+1}.json"
    #print(f"Generation File: {generation_file}")
    #print(f"New Generation File: {new_generation_file}")
    df = pd.read_csv(trial_file)
    # extract fitness score
    fitness_score = df["fitness_score"]
    fitness_score_total = 0
    for value in fitness_score:
        fitness_score_total += value
    fitness_score_avg = fitness_score_total / len(df["fitness_score"])


    top_performers = df.loc[df['fitness_score'] > fitness_score_avg, ['id', 'fitness_score']].to_dict('records')
    if len(top_performers) < 20:
        #print("Not enough fit population, allowing weaker candidates into gene pool")
        top_performers = df.loc[df['fitness_score'] > -10, ['id', 'fitness_score']].to_dict('records')
    #print("TOP PERFORMERS",top_performers)
    #for performer in df:
    #    if performer["fitness_score"] > 0:
    #        top_performers.append(performer)
    #print(f"TOP PERFORMERS: {top_performers}")


    # Elitism: keep top specimens unchanged, to be added to the new generation

    elite_count = max(2, int(len(df) * config.max_elites))  # top 10% or at least 2
    #print(elite_count)
    elite_ids = df.nlargest(elite_count, 'fitness_score')['id'].tolist()


    # Load current generation file
    generation_data = json.loads(open(generation_file).read())
    #generation_data = [item[0] if isinstance(item, list) else item for item in generation_data]
    top_performer_genes = []
    elite_genes = []
    #print(elite_ids)
    for value in elite_ids:
        genes = list(filter(lambda x: x['id'] == value, generation_data))
        #print(genes)
        if len(genes) > 0:
            elite_genes.append(genes[0])
        else:
            print(f"Elite genes were not found for generation {generation}")


    for value in top_performers:
        genes = list(filter(lambda x: x['id'] == value['id'], generation_data))
        top_performer_genes.append((genes, value['fitness_score']))

    # skip breeding for generation file since we've already got the data
    if not os.path.exists(new_generation_file):
        #print("No new generation file, beginning breeding process.")

        num_children = (max_population - elite_count) // 2
        parent_pairs = select_parents(top_performer_genes, num_children)
        #print(parent_pairs)
        children = []
        #print("Parents selected, breeding parents")
        for pa, pb in parent_pairs:
            c1, c2 = breed(pa, pb)
            children.extend([c1, c2])
        #print(f"Breeding Complete, children: {len(children)}")
        new_generation = elite_genes + children
        #print(f'Nuevo Generacion: {len(new_generation)}')
        json_string = json.dumps(new_generation, indent=4)
        # write new generation to file
        with open(new_generation_file, 'w') as f:
            f.write(json_string)
    return fitness_score_avg, top_performers

def tournament_select(population, k=3):
    """Select one individual via k-way tournament."""
    #print("Tournament Beginning...")
    candidates = random.sample(list(population), k)
    return max(candidates, key=lambda x: x[1])

def select_parents(population, num_children):
    #print("Tournament time...")
    """Return parent pairs for the next generation."""
    parents = []
    #print(f"POPULATION: {len(population)}")
    #print(f"NUMBER OF CHILDREN:{num_children}")
    for _ in range(num_children):
        p1 = tournament_select(population)
        #print("P1 Tournament End")
        p2 = tournament_select(population)
        #print("P2 Tournament End")
        while p2[0] == p1[0]:  # avoid self-mating
            p2 = tournament_select(population)
        parents.append((p1, p2))
    #print(f"Parents selected: {parents}")
    return parents

def breed(parent_a, parent_b):
    # parent_a and parent_b are lists of dicts; merge into single dicts
    parent_a_merged = {}
    for d in parent_a[0]:
        parent_a_merged.update(d)
    parent_b_merged = {}
    for d in parent_b[0]:
        parent_b_merged.update(d)

    parent_a_items = list(parent_a_merged.items())
    parent_b_items = list(parent_b_merged.items())
    mid = random.randrange(1, len(parent_a_items)-1)
    #mid = len(parent_a_items) // rand_middle_point
    #print(f"PARENT-MID: {mid}")
    child_a = dict(parent_a_items[:mid] + parent_b_items[mid:])
    child_b = dict(parent_b_items[:mid] + parent_a_items[mid:])
    child_a = mutate(child_a)
    child_b = mutate(child_b)
    #print(f'''Parent A: {parent_a}\n\n ====\nParent B: {parent_b}\n\n ====\nChild A: {child_a}\n\n ====\nChild B: {child_b}''')
    return child_a, child_b

def population_genesis(max_pop):
    if os.path.exists('populations/genesis.json'):
        return

    population = []

    for pop in range(max_pop):
        population.append(generate_chromosome())

    json_string = json.dumps(population, indent=4)

    with open('populations/genesis.json', 'w') as f:
        f.write(json_string)

def graph_fitness_performance_by_generation(symbol, trialdata):
    trialdata = np.array(trialdata, dtype=object)

    generation_labels = np.arange(1, len(trialdata) + 1)
    generation_averages = np.array([t['fitness_average'] for t in trialdata])
    profit_averages = np.array([t['profit_average'] for t in trialdata])
    diversity = np.array([t['diversity'] for t in trialdata])

    # Build scatter data for individual fitness scores
    scatter_x = []
    scatter_y = []
    for trial in trialdata:
        gen = trialdata.tolist().index(trial) + 1
        for entry in trial.get('top_performers', []):
            if isinstance(entry, dict) and 'fitness_score' in entry:
                scatter_x.append(gen)
                scatter_y.append(entry['fitness_score'])

    # ONE grid definition for all three subplots
    fig, axes = plt.subplots(4, 1, figsize=(14, 12), sharex=True)

    # --- Subplot 1: Individual fitness scores (scatter) ---
    ax = axes[0]
    if scatter_x:
        jitter = np.random.uniform(-0.15, 0.15, len(scatter_x))
        ax.scatter(np.array(scatter_x) + jitter, scatter_y, alpha=0.5, s=20, color='blue')
        ax.set_title('Individual Scores by Generation')
        ax.set_ylabel('Fitness Score')
        ax.grid(True, alpha=0.3)
    else:
        ax.text(0.5, 0.5, 'No individual scores found',
                ha='center', va='center', transform=ax.transAxes)

    # --- Subplot 2: Average fitness per generation ---
    ax = axes[1]
    if len(generation_averages):
        ax.plot(generation_labels, generation_averages, marker='o', color='red',
                 alpha=0.7, label='Generation Average')
        ax.set_title('Average Fitness per Generation')
        ax.set_ylabel('Average Fitness Score')
        ax.legend()
        ax.grid(True, alpha=0.3)

    # --- Subplot 3: Average profit per generation ---
    ax = axes[2]
    if len(profit_averages):
        ax.plot(generation_labels, profit_averages, marker='o', color='green',
                 alpha=0.7, label='Profit Average')
        ax.set_title('Average Profit per Generation')
        ax.set_xlabel('Generation')
        ax.set_ylabel('Average Profit')
        ax.legend()
        ax.grid(True, alpha=0.3)

    # --- Subplot 4: Diversity per generation ---
    ax = axes[3]
    if len(diversity):
        ax.plot(generation_labels, diversity, marker='o', color='orange',
                 alpha=0.7, label='Diversity')
        ax.set_title('Diversity per Generation')
        ax.set_xlabel('Generation')
        ax.set_ylabel('Diversity')
        ax.legend()
        ax.grid(True, alpha=0.3)

    fig.suptitle(f'{config.timeframe_file_name} - {symbol}', fontsize=16)
    fig.tight_layout()
    #plt.show()
    safe_symbol = symbol.replace("/", "_")
    plt.savefig(f'img/{config.timeframe_file_name}-{safe_symbol}.png')

def measure_diversity(population):
    """Average pairwise gene distance as fraction of range."""
    if len(population) < 2:
        return 1.0
    distances = []
    genes = list(GA_RANGES.keys())
    for i in range(min(len(population), 50)):  # sample for speed
        for j in range(i+1, min(len(population), 50)):
            dist = 0
            for gene in genes:
                low, high = GA_RANGES[gene]
                range_size = high - low
                if range_size > 0:
                    diff = abs(population[i][gene] - population[j][gene])
                    dist += diff / range_size
            distances.append(dist / len(genes))
    return np.mean(distances)
