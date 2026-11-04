import gymnasium as gym
from nes_py.wrappers import JoypadSpace
import gym_super_mario_bros
from gym_super_mario_bros.actions import SIMPLE_MOVEMENT
import numpy as np
import time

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


def main():
    env = gym.make('SuperMarioBros-v0', render_mode='human') # Renders the window
    env = JoypadSpace(env, SIMPLE_MOVEMENT) # Enables predefined simpler movements

    done = True # Resets the enviroment before moving on
    game_state = [] # 16 x 15 tiles stored here as the input for the neural network

    # Initializing the 3 layers of the neural network
    hidden_layer = Neural_Layer(208, 10)
    output_layer = Neural_Layer(10, 7)
    activation_ReLU_hidden = Activation_ReLU()
    activation_softmax = Activation_Softmax() # Using softmax activation function for output layer



    for step in range(2500):
        if done:
            state, info = env.reset(seed=123)

        grid = get_visible_grid(env) # Returns the entire grid as numbered list
        for row in grid: # Prints entire grid, row by row
            print(row)

        network_input = np.array(grid).flatten().reshape(1, -1)

        hidden_layer.forward(network_input)
        activation_ReLU_hidden.forward(hidden_layer.output)
        output_layer.forward(activation_ReLU_hidden.output)
        activation_softmax.forward(output_layer.output)

        movement = activation_softmax.output
        action = int(np.argmax(activation_softmax.output))
        
        state, reward, terminated, truncated, info = env.step(action)
        done = terminated or truncated
        time.sleep(0.05)
        env.render()
        print("Network output:", movement)
        print("Chosen action:", action)
       

        
        print("\nINFO:")
        print(info)

    env.close()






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



main()