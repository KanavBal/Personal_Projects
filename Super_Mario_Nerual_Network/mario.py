'''
This program imports a mario game, and uses a untrained neural network to try and learn to play
the game optimally. 
'''

import gymnasium as gym
from nes_py.wrappers import JoypadSpace
import gym_super_mario_bros
from gym_super_mario_bros.actions import SIMPLE_MOVEMENT
import numpy as np
import time
import random
import multiprocessing as mp

class Neural_Layer:
    # Initializes a neuron, takes amout of neurons and input pr. neuron as input
    def __init__(self, n_inputs, n_neurons): 
        # Sets random weights and biases
        self.weights = 0.10 * np.random.randn(n_inputs, n_neurons) 
        self.biases = np.zeros((1, n_neurons))
    def forward(self, inputs):
        # Forward function, that takes the inputs, and returns the output. 
        self.output = np.dot(inputs, self.weights) + self.biases

class Activation_ReLU:
    def forward(self, inputs):
        self.output = np.maximum(0, inputs)

class Activation_Softmax:
    def forward(self, inputs):
        exp_values = np.exp(inputs - np.max(inputs, axis=1, keepdims=True))
        probabilities = exp_values/np.sum(exp_values, axis=1, keepdims=True)
        self.output = probabilities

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
    # Creates an initial population of neural networks
    network_population = []
    for i in range(6):
        population = Nerual_Network(208, 10, 7)
        network_population.append(population)

    for generation in range(10):  # Number of generations

        env = gym.make('SuperMarioBros-v0', render_mode='human') # Renders the window
        env = JoypadSpace(env, SIMPLE_MOVEMENT) # Enables predefined simpler movement   

        for network in network_population:
            fitness = play_episode(env,network)
            network.fitness = fitness

        for i, network in enumerate(network_population):
            print(f"Network {i + 1}: fitness = {network.fitness}")

        network_population.sort(key=lambda network: network.fitness,reverse=True)
        print(f"Best network fitness: {network_population[0].fitness}")
        best_network = network_population[0]

        new_population = [best_network]  # Keep the best network for the next generation

        while len(new_population) < len(network_population):
            # Adding the neura netowrks to the mating pool based on their fitness
            mating_pool = []
            for network in network_population:
                n = int(network.fitness/10)  # Adjust the scaling factor as needed
                for _ in range(n):
                    mating_pool.append(network)

            while len(new_population) < len(network_population):
                #Choosing two parents from the mating pool
                parent1 = random.choice(mating_pool)
                parent2 = random.choice(mating_pool)

                # Creating a child network by crossover and mutation
                child = crossover(parent1, parent2)
                mutate(child, mutation_rate=0.01)

                # Replacing the old network with the new child network
                new_population.append(child)

        network_population = new_population
        env.close()
        







def play_episode(env, network):
    state, info = env.reset(seed=111)

    ram = env.unwrapped.ram
    mario_level_x = int(ram[0x6D]) * 256 + int(ram[0x86])

    start_x = mario_level_x
    furthest_x = mario_level_x

    steps_without_progress = 0
    score = 0
    done = False
    while not done:            
        # Gets the current grid and prints it to the console
        grid = get_visible_grid(env)
        for row in grid: # Prints entire grid, row by row
            print(row)

        network_input = np.array(grid).flatten().reshape(1, -1)
        prediction = network.predict(network_input)
        action = int(np.argmax(prediction))
        state, reward, terminated, truncated, info = env.step(action)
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
        #time.sleep(1/60)
        env.render()

    distance = furthest_x - start_x
    fitness = distance + 0.1 * score

    return fitness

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



def tile_to_ram_address(x, y): # This function returns the RAM adress of a single tile
    page = x // 16
    x_in_page = x % 16
    y_in_memory = page * 13 + y
    address = 0x500 + x_in_page + y_in_memory * 16
    return address


def finish_attempt(env,
                hidden_layer,
                output_layer,
                first_run,
                furthest_x,
                start_x,
                score,
                attempts,
                bestfitness,
                breeding_pool,
                best_tweaks):
    # Only evaluate if Mario has actually completed an attempt
    if not first_run:
        distance = furthest_x - start_x
        fitness = distance + 0.1 * score


        if fitness > bestfitness:
            bestfitness = fitness 
            best_tweaks = [
                hidden_layer.weights.copy(),
                hidden_layer.biases.copy(),
                output_layer.weights.copy(),
                output_layer.biases.copy()
            ]
            

        attempts += 1

        if attempts == 6:
            
            breeding_pool.append(best_tweaks)
            attempts = 0
            bestfitness = 0
            best_tweaks = None

            # Selects new random weights and biases for the neuron layers every time the game resets
            hidden_layer.weights = 0.10 * np.random.randn(hidden_layer.weights.shape[0], hidden_layer.weights.shape[1])
            hidden_layer.biases = np.zeros((1, hidden_layer.biases.shape[1]))

            output_layer.weights = 0.10 * np.random.randn(output_layer.weights.shape[0], output_layer.weights.shape[1])
            output_layer.biases = np.zeros((1, output_layer.biases.shape[1])) 

    # Resets the enviroment and gets the initial state and info
    state, info = env.reset(seed=111)

    # Resets the timeout functionality
    ram = env.unwrapped.ram
    mario_level_x = int(ram[0x6D]) * 256 + int(ram[0x86]) # Gets the absolute pos of mario

    start_x = mario_level_x
    furthest_x = mario_level_x
    steps_without_progress = 0
    score = 0

    first_run = False
    return (first_run, start_x,furthest_x,steps_without_progress,attempts,bestfitness,breeding_pool,best_tweaks)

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

if __name__ == "__main__":
    mp.set_start_method("spawn")
    main()


'''
#This is the old code that was used to test the neural network, but it is not used anymore. It is kept here for reference.
# Initializing the 3 layers of the neural network
    network1 = Nerual_Network(208, 10, 7) # Input layer, hidden layer, output layer

ram = env.unwrapped.ram
mario_level_x = int(ram[0x6D]) * 256 + int(ram[0x86]) # Gets the absolute pos of mario
furthest_x = mario_level_x
steps_without_progress = 0

done = True # Resets the enviroment before moving on
game_state = [] # 16 x 15 tiles stored here as the input for the neural network
bestfitness = 0
attempts = 0
breeding_pool = []
first_run = True
start_x = mario_level_x
score = 0
best_tweaks = None

    while True:
        # This if statement resets the enviroment.
        if done:
            (first_run,start_x,furthest_x,steps_without_progress,attempts,bestfitness,breeding_pool,best_tweaks
            ) = finish_attempt(
                env,network1.hidden_layer,network1.output_layer,first_run,furthest_x,start_x,score,attempts,bestfitness,breeding_pool,best_tweaks
            )
            

        grid = get_visible_grid(env) # Returns the entire grid as numbered list
        for row in grid: # Prints entire grid, row by row
            print(row)

        # Converts input to redable numpy array for neural network. 
        network_input = np.array(grid).flatten().reshape(1, -1)

        # Runs the calculations in the neural network
        prediction = network1.predict(network_input)

        movement = prediction
        action = int(np.argmax(prediction)) # Gets the index of the highest value in the output layer, which is the action to be taken
        
        state, reward, terminated, truncated, info = env.step(action)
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
        time.sleep(1/60)
        env.render()
        #print("Network output:", movement)
        print("Chosen action:", action)
       
        #print("\nINFO:")
        #print(info)

    #print(f"{best_hidden_weight}\n")
    #print(f"{best_hidden_biases}\n")
    #print(f"{best_output_biases}\n")
    #print(f"{best_output_weights}\n")
                     
'''