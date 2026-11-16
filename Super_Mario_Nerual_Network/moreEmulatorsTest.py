import gymnasium as gym
import gym_super_mario_bros
from nes_py.wrappers import JoypadSpace
from gym_super_mario_bros.actions import SIMPLE_MOVEMENT

import pygame
import numpy as np
import random


def create_env():
    env = gym.make(
        "SuperMarioBros-v0",
        render_mode="rgb_array"
    )

    env = JoypadSpace(env, SIMPLE_MOVEMENT)

    env.reset()

    return env


def main():

    number_of_emulators = 8

    environments = []

    for i in range(number_of_emulators):
        env = create_env()
        environments.append(env)

    # NES resolution
    mario_width = 256
    mario_height = 240

    # Scale each Mario display
    scale = 1

    display_width = mario_width * scale
    display_height = mario_height * scale

    # 2 × 2 layout
    rows = 4
    columns = 4

    pygame.init()

    window = pygame.display.set_mode(
        (
            display_width * columns,
            display_height * rows
        )
    )

    pygame.display.set_caption(
        "Mario Neural Network Training"
    )

    clock = pygame.time.Clock()

    running = True

    while running:

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        for i, env in enumerate(environments):

            # Random action for testing
            action = random.randint(
                0,
                env.action_space.n - 1
            )

            state, reward, terminated, truncated, info = env.step(action)

            if terminated or truncated:
                env.reset()

            # Get image from emulator
            frame = env.render()

            # Pygame expects width × height,
            # while frame is height × width
            frame = np.transpose(
                frame,
                (1, 0, 2)
            )

            surface = pygame.surfarray.make_surface(frame)

            surface = pygame.transform.scale(
                surface,
                (
                    display_width,
                    display_height
                )
            )

            # Determine where this emulator goes
            column = i % columns
            row = i // columns

            x = column * display_width
            y = row * display_height

            window.blit(
                surface,
                (x, y)
            )

        pygame.display.flip()

        clock.tick(60)

    for env in environments:
        env.close()

    pygame.quit()


if __name__ == "__main__":
    main()