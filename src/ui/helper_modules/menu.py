import os
import pygame
from typing import List, Optional, Tuple, Union
from ...config.colors import *
from ...config.constants import FONTS_PATH
from ...config import settings_store

ITEMS = ["Save Game", "Load Game", "Settings", "Main Menu", "Quit"]
CHEATS_ITEM = "Cheats"   # offered before "Main Menu" only while the debug overlay is on

class Menu:
    """A persistent menu button and dropdown menu for global game actions.
    
    Attributes:
        font: The font used for rendering menu text.
        is_open: Boolean indicating if the dropdown is currently expanded.
        items: List of labels for the menu items.
        button_width: Width of the menu button.
        button_height: Height of the menu button.
        button_rect: The rectangular area of the main menu button.
        item_height: Height of each dropdown item.
        dropdown_rect: The rectangular area of the expanded menu.
    """

    def __init__(self, screen_width: int, font: pygame.font.Font) -> None:
        """Initialize the menu dropdown for the top right of the screen.
        
        Args:
            screen_width: Width of the game screen to calculate positioning.
            font: Font for text rendering.
        """
        self.font: pygame.font.Font = font
        self.item_font: pygame.font.Font = pygame.font.Font(
            os.path.join(FONTS_PATH, "RomanAntique.ttf"), 20
        )
        self.is_open: bool = False
        self.items: List[str] = list(ITEMS)
        
        # Menu button dimensions and position
        self.button_width: int = 100
        self.button_height: int = 40
        self.button_rect: pygame.Rect = pygame.Rect(
            screen_width - self.button_width - 5,  # 5px from right edge
            10,  # 10px from top
            self.button_width,
            self.button_height
        )
        
        # Dropdown dimensions
        self.item_height: int = 40
        self._refresh_items()

    def _refresh_items(self) -> None:
        """The dropdown's items, with the cheats while the debug overlay is on, and its rect to fit."""
        self.items = list(ITEMS)
        if settings_store.get("show_map_debug"):
            self.items.insert(self.items.index("Main Menu"), CHEATS_ITEM)
        self.dropdown_rect = pygame.Rect(
            self.button_rect.x,
            self.button_rect.bottom,
            self.button_width,
            self.item_height * len(self.items)
        )

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the menu button and its dropdown menu if open.
        
        Args:
            screen: The pygame surface to draw on.
        """
        # Get mouse position for hover effect
        mouse_pos = pygame.mouse.get_pos()
        is_hovered = self.button_rect.collidepoint(mouse_pos)
        
        # Draw menu button with hover effects
        button_color = SANDY_BROWN if is_hovered else TAN
        text_color = WHITE if is_hovered else BLACK
        
        pygame.draw.rect(screen, button_color, self.button_rect)
        pygame.draw.rect(screen, DARK_BROWN, self.button_rect, 2)
        
        # Draw "Menu" text with appropriate color based on hover state
        text = self.font.render("Menu", True, text_color)
        text_rect = text.get_rect(center=self.button_rect.center)
        screen.blit(text, text_rect)
        
        # Draw dropdown if open
        if self.is_open:
            pygame.draw.rect(screen, WHITE, self.dropdown_rect)
            
            for i, item in enumerate(self.items):
                item_rect = pygame.Rect(
                    self.dropdown_rect.x,
                    self.dropdown_rect.y + (i * self.item_height),
                    self.dropdown_rect.width,
                    self.item_height
                )
                
                # Highlight on hover
                if item_rect.collidepoint(pygame.mouse.get_pos()):
                    pygame.draw.rect(screen, LIGHT_GRAY, item_rect)
                
                # Draw item text
                text = self.item_font.render(item, True, BLACK)
                text_rect = text.get_rect(center=item_rect.center)
                screen.blit(text, text_rect)
                
                # Draw separator line
                if i < len(self.items) - 1:
                    pygame.draw.line(screen, DARK_GRAY,
                                   (item_rect.left, item_rect.bottom),
                                   (item_rect.right, item_rect.bottom))
                # Draw dropdown border    
                pygame.draw.rect(screen, DARK_GRAY, self.dropdown_rect, 2)

    def handle_click(self, pos: Tuple[int, int]) -> Optional[str]:
        """Handle mouse clicks on the menu button or dropdown items.
        
        Args:
            pos: The (x, y) mouse position of the click.
            
        Returns:
            Optional[str]: The name of the clicked menu item, "_menu_toggled" if the
            menu was opened/closed (to block click propagation), or None if the menu
            was not involved.
        """
        if self.button_rect.collidepoint(pos):
            self.is_open = not self.is_open
            if self.is_open:
                self._refresh_items()
            return "_menu_toggled"
            
        if self.is_open and self.dropdown_rect.collidepoint(pos):
            clicked_index = (pos[1] - self.dropdown_rect.y) // self.item_height
            if 0 <= clicked_index < len(self.items):
                self.is_open = False
                return self.items[clicked_index]
        
        # If menu was open and click was outside, close it and consume the click
        if self.is_open:
            self.is_open = False
            return "_menu_toggled"
        
        return None
