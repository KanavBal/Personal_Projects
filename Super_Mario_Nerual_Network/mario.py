'''
This program imports a mario game, and uses an untrained neural network to try and learn to play
the game optimally. 
'''

# Importing necessary libraries

# For running mario:
import gymnasium as gym
from nes_py.wrappers import JoypadSpace
import gym_super_mario_bros
from gym_super_mario_bros.actions import SIMPLE_MOVEMENT

# For mathematics:
import numpy as np
import time
import random
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg

# For data processing
import multiprocessing as mp
import csv

# For display:
import pygame

# For saving files:
from pathlib import Path

# File saving settings
BASE_DIR = Path(__file__).resolve().parent
NETWORK_DIR = BASE_DIR / "Saved_Networks"

NETWORK_DIR.mkdir(exist_ok=True)

# Defines a single layer of neurons
class Neural_Layer:
    # Initializes a neuron, takes amout of neurons and input pr. neuron as input
    def __init__(self, n_inputs, n_neurons): 
        # Sets random weights and biases
        self.weights = 0.10 * np.random.randn(n_inputs, n_neurons) 
        self.biases = np.zeros((1, n_neurons))
    def forward(self, inputs):
        # Forward function, that takes the inputs, and returns the output. 
        self.output = np.dot(inputs, self.weights) + self.biases

# Defines Rectified Linear Unit function for a single neuron (Makes all negative values = 0)
class Activation_ReLU:
    def forward(self, inputs):
        self.output = np.maximum(0, inputs)

# Defines Softmax function, used for all output layers, that converts outputs to a probabilty between possible moves. 
class Activation_Softmax:
    def forward(self, inputs):
        exp_values = np.exp(inputs - np.max(inputs, axis=1, keepdims=True))
        probabilities = exp_values/np.sum(exp_values, axis=1, keepdims=True)
        self.output = probabilities

# Defines an entire neural network. 
class Nerual_Network:
    def __init__(self, input_size, hidden_size, output_size):
        self.hidden_layer = Neural_Layer(input_size, hidden_size)
        self.output_layer = Neural_Layer(hidden_size, output_size)
        self.activation_ReLU_hidden = Activation_ReLU()
        self.activation_softmax = Activation_Softmax()
        self.fitness = 0

    def predict(self, inputs):
        self.hidden_layer.forward(inputs)
        self.activation_ReLU_hidden.forward(self.hidden_layer.output)
        self.output_layer.forward(self.activation_ReLU_hidden.output)
        self.activation_softmax.forward(self.output_layer.output)
        return self.activation_softmax.output

# Button definitions:
mutation_decrease = pygame.Rect(950, 150, 40, 35)
mutation_increase = pygame.Rect(1160, 150, 40, 35)

# Speed dropdown definitions:
speed_dropdown = pygame.Rect(950, 210, 250, 35)

speed_options = [
    ("0.25x Speed", 15),
    ("0.5x Speed", 30),
    ("1x Speed", 60),
    ("2x Speed", 120),
    ("4x Speed", 240),
    ("Unlimited", 0)
]

def main():
    # Set parameters for simulation
    best_network_total = float('-inf')
    best_fitness_list = []
    generations_list = []
    graph = None
    csv_name = "data.csv"
    completed_generations = 0

    # Settings for training
    generations = 500
    population_size = 32
    display_emulators = 8
    mutation_rate = 0.05
    worker_processes = 8


    try:
        # Load best network and load the best fitness 
        best_network = load_network("best_network")
        network_population = [best_network] + [None] * (population_size - 1)
        best_network_total = best_network.fitness

        # Load remaining networks
        for i in range(population_size):
            network_population[i] = load_network(f"network_{i+1}")

    except FileNotFoundError:
        # Assigns default values if no files are created yet
        network_population = [None] * population_size
        best_network_total = float("-inf")

    # Loading data from CSV file
    try:
        with open(NETWORK_DIR / csv_name, "r") as file:
            reader = csv.DictReader(file)
            for line in reader:
                completed_generations += 1
                generations_list.append(float(line["generation"]))
                best_fitness_list.append(float(line["best_fitness"]))
        if best_fitness_list:
            best_network_total = max(best_network_total,max(best_fitness_list))        

        generations = generations - completed_generations

    except FileNotFoundError:
        with open(NETWORK_DIR / csv_name, "a") as file:
            writer = csv.DictWriter(file, fieldnames=["generation", "best_fitness"])
            writer.writeheader()



    # Initialize Pygame
    pygame.init()

    if generations_list:
        graph = graph_to_surface(generations_list,best_fitness_list)

    # Settings for pygame window
    # 1230
    screen = pygame.display.set_mode((1500, 810))
    pygame.display.set_caption("Neuroevolution")
    # Clock for pygame to keep time
    clock = pygame.time.Clock()

    try:

        with mp.Manager() as manager:
            # Directory that keeps track of the data for current frames on each pygame window
            frames = manager.dict()
            emulator_speed = manager.Value("i", 60)
            dropdown_open = False

            with mp.Pool(processes=worker_processes) as pool:
                # Repeat this loop for every generation
                for generation in range(generations):
                    pygame.display.set_caption(f"Super Mario | Neuroevolution")
                    frames.clear()

                    # Prepare arguments for each emulator
                    arguments = [(i, network_population[i], frames, emulator_speed) for i in range(population_size)]
                    # Start emulators in the background
                    result = pool.starmap_async(run_networks,arguments)

                    # Update Pygame while emulators are running
                    while not result.ready():
                        for event in pygame.event.get():
                            if event.type == pygame.QUIT:
                                return
                            if event.type == pygame.MOUSEBUTTONDOWN:
                                if event.button == 1:

                                    # Increase or decrease mutation rate if buttons are pressed
                                    if mutation_increase.collidepoint(event.pos):
                                        mutation_rate = min(1.0, mutation_rate + 0.005)

                                    elif mutation_decrease.collidepoint(event.pos):
                                        mutation_rate = max(0.0, mutation_rate - 0.005)

                                    # Change emulator speed with input from dropdown
                                    if speed_dropdown.collidepoint(event.pos):
                                        dropdown_open = not dropdown_open

                                    elif dropdown_open:

                                        for i, (label, fps) in enumerate(speed_options):
                                            rect = pygame.Rect(speed_dropdown.x, speed_dropdown.bottom + i * 35,speed_dropdown.width,35)

                                            if rect.collidepoint(event.pos):
                                                emulator_speed.value = fps
                                                break

                                        dropdown_open = False

                        create_emulators(screen,frames,display_emulators, best_network_total, generation, graph, completed_generations, population_size, mutation_rate, emulator_speed, dropdown_open)
                        clock.tick(30)

                    # Retrieve evaluated neural networks
                    network_population = result.get()

                    # Display statistics
                    best_network = max(network_population,key=lambda network: network.fitness)
                    generations_list.append(generation + 1 + completed_generations)
                    best_fitness_list.append(best_network.fitness)

                    # Generate graph
                    graph = graph_to_surface(generations_list, best_fitness_list)

                    best_network_total = save_progress(
                        best_network,
                        best_network_total,
                        population_size,
                        network_population,
                        csv_name,
                        generation,
                        completed_generations
                        )
                    # Do not breed after final generation
                    if generation == generations - 1:
                        break

                    network_population = create_new_generation(generation,population_size,network_population, mutation_rate)
    finally:
        pygame.quit()
        

# Creates the new next generation of neural networks        
def create_new_generation(generation, population_size, network_population, mutation_rate):
    # Rank the networks by their fitness in the network_population list
    network_population.sort(key=lambda network: network.fitness,reverse=True)

    # Select the best network and keep it for next round 
    best_network = network_population[0]

    # Create mating pool
    mating_pool = []

    for network in network_population:
        n = max(1, int(network.fitness / 10))
        for _ in range(n):
            mating_pool.append(network)

    # Preserve the best network
    new_population = [best_network]

    # Create children
    while len(new_population) < population_size:
        parent1 = random.choice(mating_pool) # Choose random parent A
        parent2 = random.choice(mating_pool) # Choose random parent B 
        child = crossover(parent1, parent2) # Create chile of random parents

        mutate(child, mutation_rate) # Mutate chile

        new_population.append(child) # Add child to population of new networks

    return new_population
    
# Runs the mario game with the input from the neural network
def run_networks(network_id, network, frames, emulator_speed):
    # Creates a network if one is not passed to the function
    if network is None:
        network = Nerual_Network(208, 18, 7)

    env = gym.make('SuperMarioBros-v0', render_mode=None) # Renders the window
    env = JoypadSpace(env, SIMPLE_MOVEMENT) # Enables predefined simpler movement 

    try:
        # Run the network and assign fitness
        network.fitness = play_episode(env, network, network_id, frames, emulator_speed)
    finally:
        env.close()
    
    return network

# Creates the emulators that pygame can display
def create_emulators(screen, frames, display_emulators, best_network_total, generation, graph, completed_generation, population_size, mutation_rate, emulator_speed, dropdown_open):
    screen.fill((25, 25, 25))

    width = 216
    height = 195

    panel_width = 225
    panel_height = 255

    columns = 4
    gap = 7

    font = pygame.font.SysFont("Arial", 18)

    ranked_networks = sorted(frames.items(),key=lambda item: item[1][1],reverse=True)
    top_networks = ranked_networks[:display_emulators]

    for i, (network_id, data) in enumerate(top_networks):

        frame, fitness, score = data

        # Create an individual container
        panel = pygame.Surface((panel_width, panel_height))
        panel.fill((40, 40, 40))

        # Create and display the emulator image
        if frame is not None:
            surface = pygame.surfarray.make_surface(np.transpose(frame, (1, 0, 2)))
            surface = pygame.transform.scale(surface, (width, height))
            panel.blit(surface, (6, 5))

        # Add text underneath the emulator
        text = font.render(f"Rank: {i + 1} | Network: {network_id + 1}",True,(255, 255, 255))
        panel.blit(text, (7.5, 213.75))

        # Add fitness number for each neural network:
        text = font.render(f"Fitness: {fitness:.1f}",True,(255, 255, 255))
        panel.blit(text, (7.5, 232.5))
        


        # Calculate the position of the panel
        x = (i % columns) * (panel_width + gap)
        y = (i // columns) * (panel_height + gap)

        # Display the entire panel
        screen.blit(panel, (x, y))

    # Create data graph display container
    panel = pygame.Surface((921, 286))
    panel.fill((40, 40, 40))

    if graph is not None:
        panel.blit(graph, (0, 0))

    screen.blit(panel, (0, 525))

    # Create data text display container
    panel = pygame.Surface((579, 810))
    panel.fill((40, 40, 40))

    if best_network_total != float('-inf'):
        text = font.render(f"Best Fitness: {best_network_total}",True,(255, 255, 255))
        panel.blit(text, (10, 20))
    else:
        text = font.render(f"No best fitness calculated yet.",True,(255, 255, 255))
        panel.blit(text, (10, 20))

    text = font.render(f"Generation: {generation + 1 + completed_generation}",True,(255, 255, 255))
    panel.blit(text, (10, 50))

    text = font.render(f"Total population: {population_size}",True,(255, 255, 255))
    panel.blit(text, (10, 80))
    screen.blit(panel, (930, 0))

    draw_controls(screen, mutation_rate)

    draw_speed_dropdown(screen, emulator_speed, dropdown_open)

    pygame.display.flip()

    

# Plays a single mario game, and returns the fitness of the neural network
def play_episode(env, network, network_id, frames, emulator_speed):
    state, info = env.reset(seed=567)

    ram = env.unwrapped.ram
    mario_level_x = int(ram[0x6D]) * 256 + int(ram[0x86])

    start_x = mario_level_x
    furthest_x = mario_level_x

    steps_without_progress = 0
    score = 0
    done = False
    last_frame_time = 0
    while not done:            
        # Gets the current grid and prints it to the console
        grid = get_visible_grid(env)

        ''' # Prints entire grid, row by row in console
        for row in grid: 
            print(row)
        '''

        network_input = np.array(grid).flatten().reshape(1, -1)
        prediction = network.predict(network_input)
        action = int(np.argmax(prediction))
        state, reward, terminated, truncated, info = env.step(action)        

        # Set the speed of emulators
        fps = emulator_speed.value
        if fps > 0:
            time.sleep(1 / fps)

        score = info["score"]
        ram = env.unwrapped.ram
        mario_level_x = int(ram[0x6D]) * 256 + int(ram[0x86]) # Gets the absolute pos of mario

        # Determans how far mario has come and if it is further than before
        if mario_level_x > furthest_x:
            furthest_x = mario_level_x
            steps_without_progress = 0
        else:
            steps_without_progress += 1

        # Sets timeout to true if mario has not made progress for too long (x seconds)
        if steps_without_progress > 60*10:
            timeout = True
        else:
            timeout = False

        done = terminated or truncated or timeout

        # Calculate current fitness
        distance = furthest_x - start_x
        fitness = distance + 0.1 * score

        # Share current data with main process
        current_time = time.monotonic()

        if current_time - last_frame_time >= 1 / 30 or done:
            frames[network_id] = (state.copy(),fitness,score)

            last_frame_time = current_time

    return fitness

# Creates the grud that the neural network uses as input for the calculations
def get_visible_grid(env):
    ram = env.unwrapped.ram

    mario_level_x = int(ram[0x6D]) * 256 + int(ram[0x86]) # Gets the absolute pos of mario
    mario_screen_x = int(ram[0x3AD]) # Gets the relative pos of mario
    screen_left_x = mario_level_x - mario_screen_x # Distance to left side of screen
    screen_start_tile = round(screen_left_x / 16) # Tile from where the screen starts

    grid = []

    # Mario posistion from RAM
    mario_x = int(ram[0x3AD]) 
    mario_y = int(ram[0x3B8]) + 16

    # Mario pos converted to tiles
    mario_tile_x = (mario_x + 8) // 16 
    mario_tile_y = (mario_y - 32) // 16

    for y in range(13):
        row = []
        # Starts by creating an entire grid with only blocks and air
        for i in range(16):
            x = (screen_start_tile + i) % 32 # X-pos of tile
            address = tile_to_ram_address(x, y) # RAM andress of the tile being converted
            tile = ram[address] # Info about the tile

            if tile == 0: # Render a 1 if there is not air
                row.append(0)
            else:
                row.append(1)
        grid.append(row)

    # Replaces the current block with a 2 if mario is on the tile
    if 0 <= mario_tile_x < 16 and 0 <= mario_tile_y < 13: # Checks if mario is within the bounds
        grid[mario_tile_y][mario_tile_x] = 2

    for i in range(5):
        active = ram[0x0F + i]

        if active:
            # Finding position, and then relative pos for each axis:
            enemy_world_x = (int(ram[0x6E + i]) * 256 + int(ram[0x87 + i])) 
            enemy_screen_x = enemy_world_x - screen_left_x
            #Y:
            enemy_y = int(ram[0xCF + i])
            # Grid/tiles corrdinates:
            enemy_tile_x = (enemy_screen_x + 8) // 16
            enemy_tile_y = (enemy_y + 8 - 32) // 16

            if 0 <= enemy_tile_x < 16 and 0 <= enemy_tile_y < 13: # Checking if pos is valid
                grid[enemy_tile_y][enemy_tile_x] = -1 # Adding a value for an enemy
    return grid


# Returns the RAM address of a single tile
def tile_to_ram_address(x, y): 
    page = x // 16
    x_in_page = x % 16
    y_in_memory = page * 13 + y
    address = 0x500 + x_in_page + y_in_memory * 16
    return address


# This function creates a child neural network by combining the weights and biases of two parent networks
def crossover(parent1, parent2): 
    child = Nerual_Network(parent1.hidden_layer.weights.shape[0], parent1.hidden_layer.weights.shape[1], parent1.output_layer.weights.shape[1])
    
    # Crossover for hidden layer weights
    midpoint = random.randint(0, parent1.hidden_layer.weights.size - 1)
    child.hidden_layer.weights.flat[:midpoint] = parent1.hidden_layer.weights.flat[:midpoint]
    child.hidden_layer.weights.flat[midpoint:] = parent2.hidden_layer.weights.flat[midpoint:]

    # Crossover for hidden layer biases
    midpoint = random.randint(0, parent1.hidden_layer.biases.size - 1)
    child.hidden_layer.biases.flat[:midpoint] = parent1.hidden_layer.biases.flat[:midpoint]
    child.hidden_layer.biases.flat[midpoint:] = parent2.hidden_layer.biases.flat[midpoint:]

    # Crossover for output layer weights
    midpoint = random.randint(0, parent1.output_layer.weights.size - 1)
    child.output_layer.weights.flat[:midpoint] = parent1.output_layer.weights.flat[:midpoint]
    child.output_layer.weights.flat[midpoint:] = parent2.output_layer.weights.flat[midpoint:]

    # Crossover for output layer biases
    midpoint = random.randint(0, parent1.output_layer.biases.size - 1)
    child.output_layer.biases.flat[:midpoint] = parent1.output_layer.biases.flat[:midpoint]
    child.output_layer.biases.flat[midpoint:] = parent2.output_layer.biases.flat[midpoint:]

    return child

# This function mutates the weights and biases of a neural network based on a given mutation rate
def mutate(network, mutation_rate):
    # Mutate hidden layer weights
    for i in range(network.hidden_layer.weights.shape[0]):
        for j in range(network.hidden_layer.weights.shape[1]):
            if random.random() < mutation_rate:
                network.hidden_layer.weights[i, j] += np.random.normal(0,0.05)

    # Mutate hidden layer biases
    for i in range(network.hidden_layer.biases.shape[1]):
        if random.random() < mutation_rate:
            network.hidden_layer.biases[0, i] += np.random.normal(0,0.05)

    # Mutate output layer weights
    for i in range(network.output_layer.weights.shape[0]):
        for j in range(network.output_layer.weights.shape[1]):
            if random.random() < mutation_rate:
                network.output_layer.weights[i, j] += np.random.normal(0,0.05)

    # Mutate output layer biases
    for i in range(network.output_layer.biases.shape[1]):
        if random.random() < mutation_rate:
            network.output_layer.biases[0, i] += np.random.normal(0,0.05)

# Saves a neural networks weights and biases to file
def save_network(network, name):
    filename = f"{name}.npz"
    np.savez(
        NETWORK_DIR / filename,
        hidden_weights=network.hidden_layer.weights,
        hidden_biases=network.hidden_layer.biases,
        output_weights=network.output_layer.weights,
        output_biases=network.output_layer.biases,
        fitness=network.fitness
    )

# Loads a neural networks weights and biases from file
def load_network(name):
    filename = f"{name}.npz"
    with np.load(NETWORK_DIR / filename) as data:
        network = Nerual_Network(208, 18, 7)
        network.hidden_layer.weights = data["hidden_weights"]
        network.hidden_layer.biases = data["hidden_biases"]

        network.output_layer.weights = data["output_weights"]
        network.output_layer.biases = data["output_biases"]

        network.fitness = float(data["fitness"])

    return network

def create_graph(generations, fitness):
    fig = Figure(figsize=(9.21, 2.86), dpi=100)
    ax = fig.add_subplot(111)

    # Background
    fig.set_facecolor("#282828")
    ax.set_facecolor("#282828")

    # Plot
    ax.plot(generations,fitness,color="#00CC88",linewidth=2,marker="o",markersize=3)

    # Shading underneath graph
    ax.fill_between(generations,fitness,color="#00CC88",alpha=0.08)

    # Title
    ax.set_title("Fitness History",color="white",fontsize=15,fontweight="bold",loc="left")

    # Axis labels
    ax.set_xlabel("Generation", color="#BBBBBB", fontsize=10)

    ax.set_ylabel("Fitness", color="#BBBBBB", fontsize=10)

    # Axis numbers
    ax.tick_params(colors="#AAAAAA", labelsize=10)

    # Gridlines
    ax.grid(True,axis="y",color="white",linestyle="--",alpha=0.1)

    # Borders
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["bottom"].set_color("#555555")
    ax.spines["left"].set_color("#555555")

    # Layout
    fig.tight_layout(pad=1.5)

    return fig


def graph_to_surface(generations, fitness):
    fig = create_graph(generations, fitness)

    canvas = FigureCanvasAgg(fig)
    canvas.draw()

    buffer = canvas.buffer_rgba()
    size = canvas.get_width_height()

    return pygame.image.frombuffer(buffer, size, "RGBA").copy()

def save_progress(best_network, best_network_total, population_size, network_population, csv_name, generation, completed_generations):
    # Save best network in it's own file 
    if best_network.fitness > best_network_total:
        best_network_total = best_network.fitness
        save_network(best_network, "best_network")

    # Save all networks
    for i in range(population_size):
        save_network(network_population[i], f"network_{i+1}")

    # Save information about training to CSV file:
    with open(NETWORK_DIR / csv_name, "a") as file:
        writer = csv.DictWriter(file, fieldnames=["generation", "best_fitness"])
        writer.writerow({"generation": generation + 1 + completed_generations, "best_fitness": best_network.fitness})

    return best_network_total


def draw_controls(screen, mutation_rate):
    font = pygame.font.SysFont("Arial", 20)

    # Mutation rate buttons:
    pygame.draw.rect(screen, (60, 60, 60),mutation_decrease, border_radius=5)
    pygame.draw.rect(screen, (60, 60, 60),mutation_increase, border_radius=5)

    minus = font.render("-", True, (255, 255, 255))
    plus = font.render("+", True, (255, 255, 255))

    screen.blit(minus, minus.get_rect(center=mutation_decrease.center))
    screen.blit(plus, plus.get_rect(center=mutation_increase.center))
    text = font.render(f"Mutation: {mutation_rate * 100:.1f}%",True, (0, 204, 136))
    screen.blit(text, (1000, 155))


def draw_speed_dropdown(screen, emulator_speed, dropdown_open):
    font = pygame.font.SysFont("Arial", 18)

    pygame.draw.rect(screen, (60, 60, 60), speed_dropdown)

    selected = next(
        label for label, fps in speed_options
        if fps == emulator_speed.value
    )

    text = font.render(selected + "  ▼", True, (255, 255, 255))

    screen.blit(text, (speed_dropdown.x + 10, speed_dropdown.y + 7))

    if dropdown_open:
        for i, (label, fps) in enumerate(speed_options):
            rect = pygame.Rect(speed_dropdown.x,speed_dropdown.bottom + i * 35,speed_dropdown.width,35)

            pygame.draw.rect(screen, (70, 70, 70), rect)
            text = font.render(label, True, (255, 255, 255))
            screen.blit(text, (rect.x + 10, rect.y + 7))


if __name__ == "__main__":
    mp.set_start_method("spawn")
    main()
