'''
This program imports a mario game, and uses an untrained neural network to try and learn to play
the game optimally. 
'''

# Importing necessary libraries
import gymnasium as gym
from nes_py.wrappers import JoypadSpace
import gym_super_mario_bros
from gym_super_mario_bros.actions import SIMPLE_MOVEMENT
import numpy as np
import time
import random
import multiprocessing as mp
import pygame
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



def main():
    # Set parameters for simulation
    best_network_total = float('-inf')
    population_size = 8
    generations = 10

    try:
        # Load best network and load the best fitness 
        best_network = load_network("best_network")
        network_population = [best_network] + [None] * (population_size - 1)
        best_fitness_total = best_network.fitness

        # Load remaining networks
        for i in range(population_size):
            network_population[i] = load_network(f"network_{i}")

    except FileNotFoundError:
        # Assigns default values if no files are created yet
        network_population = [None] * population_size
        best_fitness_total = float("-inf")

    # Initialize Pygame
    pygame.init()

    # Settings for pygame window
    screen = pygame.display.set_mode((1230, 810))
    pygame.display.set_caption("Neuroevolution")
    # Clock for pygame to keep time
    clock = pygame.time.Clock()

    try:

        with mp.Manager() as manager:
            # Directory that keeps track of the data for current frames on each pygame window
            frames = manager.dict()

            with mp.Pool(processes=population_size) as pool:
                # Repeat this loop for every generation
                for generation in range(generations):
                    pygame.display.set_caption(f"Super Mario | Neuroevolution")
                    frames.clear()

                    # Prepare arguments for each emulator
                    arguments = [(i, network_population[i], frames) for i in range(population_size)]
                    # Start emulators in the background
                    result = pool.starmap_async(run_networks,arguments)

                    # Update Pygame while emulators are running
                    while not result.ready():
                        for event in pygame.event.get():
                            if event.type == pygame.QUIT:
                                return

                        create_emulators(screen,frames,population_size, best_network_total, generation)
                        clock.tick(30)

                    # Retrieve evaluated neural networks
                    network_population = result.get()

                    # Display statistics
                    best_network = max(network_population,key=lambda network: network.fitness)

                    # Save all networks 
                    if best_network.fitness > best_network_total:
                        best_network_total = best_network.fitness

                    for i in range(population_size):
                        if network_population[i].fitness >= best_network_total:
                            save_network(best_network, "best_network")
                        else:
                            save_network(network_population[i], f"network_{i}")
                        
                    # Do not breed after final generation
                    if generation == generations - 1:
                        break

                    network_population = create_new_generation(generation,population_size,network_population)

    finally:
        pygame.quit()
        

# Creates the new next generation of neural networks        
def create_new_generation(generation, population_size, network_population):
    # Rank the networks by their fitness in the network_population list
    network_population.sort(key=lambda network: network.fitness,reverse=True)

    # Select the best network and keep it for next round 
    best_network = network_population[0]
    print(f"Generation: {generation + 1}")
    print(f"Best fitness: {best_network.fitness}")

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

        mutate(child, mutation_rate=0.01) # Mutate chile

        new_population.append(child) # Add child to population of new networks

    return new_population
    
# Runs the mario game with the input from the neural network
def run_networks(network_id, network, frames):
    # Creates a network if one is not passed to the function
    if network is None:
        network = Nerual_Network(208, 10, 7)

    env = gym.make('SuperMarioBros-v0', render_mode=None) # Renders the window
    env = JoypadSpace(env, SIMPLE_MOVEMENT) # Enables predefined simpler movement 

    try:
        # Run the network and assign fitness
        network.fitness = play_episode(env, network, network_id, frames)
    finally:
        env.close()
    
    return network

# Creates the emulators that pygame can display
def create_emulators(screen, frames, population_size, best_network_total, generation):
    screen.fill((25, 25, 25))

    width = 288
    height = 270

    panel_width = 300
    panel_height = 340

    columns = 4
    gap = 10

    font = pygame.font.SysFont("Arial", 18)

    for i in range(population_size):

        data = frames.get(i)
        if data is not None:
            frame, fitness, score = data
        else:
            frame = None
            fitness = 0
            score = 0

        # Create an individual container
        panel = pygame.Surface((panel_width, panel_height))
        panel.fill((40, 40, 40))

        # Create and display the emulator image
        if frame is not None:
            surface = pygame.surfarray.make_surface(np.transpose(frame, (1, 0, 2)))
            surface = pygame.transform.scale(surface, (width, height))
            panel.blit(surface, (6, 5))

        # Add text underneath the emulator
        text = font.render(f"Network {i + 1}",True,(255, 255, 255))
        panel.blit(text, (10, 285))

        # Add fitness number for each neural network:
        text = font.render(f"Fitness: {fitness:.1f}",True,(255, 255, 255))
        panel.blit(text, (10, 310))
        


        # Calculate the position of the panel
        x = (i % columns) * (panel_width + gap)
        y = (i // columns) * (panel_height + gap)

        # Display the entire panel
        screen.blit(panel, (x, y))

    # Create data display container
    panel = pygame.Surface((1230, 110))
    panel.fill((40, 40, 40))

    if best_network_total != float('-inf'):
        text = font.render(f"Best Fitness: {best_network_total}",True,(255, 255, 255))
        panel.blit(text, (10, 20))
    else:
        text = font.render(f"No best fitness calculated yet.",True,(255, 255, 255))
        panel.blit(text, (10, 20))

    text = font.render(f"Generation: {generation + 1}",True,(255, 255, 255))
    panel.blit(text, (10, 50))

    screen.blit(panel, (0, 700))

    pygame.display.flip()

# Plays a single mario game, and returns the fitness of the neural network
def play_episode(env, network, network_id, frames):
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

        time.sleep(1/60)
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
        network = Nerual_Network(208, 10, 7)
        network.hidden_layer.weights = data["hidden_weights"]
        network.hidden_layer.biases = data["hidden_biases"]

        network.output_layer.weights = data["output_weights"]
        network.output_layer.biases = data["output_biases"]

        network.fitness = float(data["fitness"])

    return network


if __name__ == "__main__":
    mp.set_start_method("spawn")
    main()
