import pygame
from typing import Any, Dict, List, Optional, Tuple
from .keyboard_handler import handle_keyboard_input
from .mouse_handler import handle_mouse_click
from ..ui.helper_modules.info_window import InfoWindow

class EventHandler:
    """Handles all user input and system events for the game.
    
    This class dispatches events to keyboard and mouse handlers, manages
    the game's running state, and handles specialized events like music transitions.
    """
    
    def __init__(self) -> None:
        """Initialize the event handler."""
        self.running: bool = True

    def handle_events(self, 
                      event: pygame.event.Event, 
                      game_state: Any, 
                      goods: List[Any], 
                      depot: Any, 
                      buttons: Dict[str, pygame.Rect]) -> bool:
        """Process a single pygame event and update game state accordingly.
        
        Args:
            event: The pygame event to process.
            game_state: The current game state object.
            goods: List of all interactive goods in the market.
            depot: The player's depot/inventory object.
            buttons: A dictionary of interactive UI button rectangles.
            
        Returns:
            bool: The current running state of the game (False if quit).
        """
        if event.type == pygame.QUIT:
            self.running = False

        # Handle Contract View
        if game_state.contract_acquisition:
            game_state.contract_acquisition.handle_event(event)
            if not game_state.contract_acquisition.active:
                game_state.contract_acquisition = None
                game_state.time_level = game_state.previous_time_level

            # Consume input events if contract is active
            if event.type in [pygame.KEYDOWN, pygame.KEYUP, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION, pygame.MOUSEWHEEL]:
                return self.running

        # Handle an active minigame overlay (e.g. woodhacking) — same exclusive
        # input pattern as the contract view above.
        if game_state.minigame:
            game_state.minigame.handle_event(event)
            if not game_state.minigame.active:
                game_state.minigame = None
                game_state.time_level = game_state.previous_time_level

            if event.type in [pygame.KEYDOWN, pygame.KEYUP, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION, pygame.MOUSEWHEEL]:
                return self.running

        # Handle music end event to play the next song
        if hasattr(game_state.game, 'sound_control') and event.type == game_state.game.sound_control.MUSIC_END_EVENT:
            game_state.game.sound_control.handle_music_end_event(game_state.game)
            return self.running

        # A story dialogue takes the keys: Enter or Space go on, nothing else
        # (Space would otherwise start the clock under it)
        dialogue = getattr(game_state, 'dialogue', None)
        if dialogue and event.type in (pygame.KEYDOWN, pygame.KEYUP):
            if event.type == pygame.KEYDOWN and not game_state.info_window:
                answer = dialogue.handle_key(event)
                if answer:
                    from ..ui.helper_modules.dialogue import answer_dialogue
                    answer_dialogue(game_state, answer)
            return self.running

        # The tools work on the town, not inside a building (models/interior/)
        outdoors = not getattr(getattr(game_state.game, 'game_map', None), 'inside', False)
        # The building hammer in hand takes the clicks on the farm's plans (building_hammer.py)
        hammer = getattr(game_state.game, 'building_hammer', None)
        if (outdoors and hammer is not None and not game_state.info_window and not getattr(game_state, 'dialogue', None)
                and hammer.handle_event(event, game_state)):
            return self.running
        # And the felling axe the clicks on the trees of the player's land (felling_axe.py)
        axe = getattr(game_state.game, 'felling_axe', None)
        if (outdoors and axe is not None and not game_state.info_window and not getattr(game_state, 'dialogue', None)
                and axe.handle_event(event, game_state)):
            return self.running
        # And the bucket the clicks on wells, barrels, troughs and the ground (water_bucket.py)
        bucket = getattr(game_state.game, 'water_bucket', None)
        if (outdoors and bucket is not None and not game_state.info_window and not getattr(game_state, 'dialogue', None)
                and bucket.handle_event(event, game_state)):
            return self.running

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_q and not game_state.info_window:
                game_state.info_window = InfoWindow(game_state.screen,
                                                    "Do you want to quit?",
                                                    ["Back", "Quit"],
                                                    game_state.font,
                                                    game_state.game)
            elif game_state.info_window and hasattr(game_state.info_window, 'handle_key'):
                # Modal info window has keyboard focus: Tab/arrows move the
                # selection, Enter confirms it.
                choice = game_state.info_window.handle_key(event)
                self._apply_info_window_choice(choice, game_state)
            elif not (game_state.info_window and hasattr(game_state.info_window, 'handle_event')):
                handle_keyboard_input(event, game_state, goods, depot)
                
        # Pass event to info_window if it supports handle_event
        if game_state.info_window and hasattr(game_state.info_window, 'handle_event'):
            game_state.info_window.handle_event(event)
            
        # Building on the farm takes the map's clicks and its keys while it is open (farm_build_mode.py)
        farm_build = getattr(game_state, 'farm_build', None)
        if (farm_build is not None and not game_state.info_window and not getattr(game_state, 'dialogue', None)
                and farm_build.handle_event(event, game_state)):
            return self.running

        # The town plan zooms and is dragged around while it is shown and
        # nothing is open over it
        town_plan = getattr(game_state.game, 'town_plan', None)
        if (town_plan is not None
                and not game_state.info_window
                and not getattr(game_state, 'dialogue', None)
                and not any(d.is_open for d in game_state.dropdowns.values())
                and not (hasattr(game_state.game, 'menu') and game_state.game.menu.is_open)
                and town_plan.handle_event(event)):
            return self.running

        # Right-click: toggle volume slider on the music button
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            if hasattr(game_state.game, 'sound_control'):
                game_state.game.sound_control.handle_right_click(event.pos)
            # ...or pin a good to the top bar (or unpin it) from its box in the market view
            if not game_state.info_window:
                toggle_pin_at(game_state, event.pos)

        # Left mouse-down: may start a slider drag (checked before normal click routing)
        _slider_consumed = False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if hasattr(game_state.game, 'sound_control'):
                _slider_consumed = game_state.game.sound_control.handle_mouse_down(event.pos)

        if event.type == pygame.MOUSEMOTION:
            if hasattr(game_state.game, 'sound_control'):
                game_state.game.sound_control.handle_mouse_motion(event.pos)

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if hasattr(game_state.game, 'sound_control'):
                game_state.game.sound_control.handle_mouse_up()

        if not _slider_consumed and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # The intro's address note: a click on it unfolds it, any click folds it again
            note = getattr(game_state.game, 'address_note', None)
            if (note is not None and not game_state.info_window and not getattr(game_state, 'dialogue', None)
                    and note.handle_click(event.pos)):
                return self.running
            if game_state.info_window:
                if hasattr(game_state.info_window, 'handle_click'):
                    choice = game_state.info_window.handle_click(event.pos)
                    self._apply_info_window_choice(choice, game_state)
            else:
                handle_mouse_click(pygame.mouse.get_pos(), buttons, game_state, goods, depot)

        elif event.type == pygame.MOUSEWHEEL:
            mouse_pos = pygame.mouse.get_pos()
            scroll_speed = 20

            # Don't zoom the map when a scrollable dialog has consumed the event
            if game_state.info_window and hasattr(game_state.info_window, '_max_scroll'):
                return self.running

            # Check if map is active and mouse is over map area
            if game_state.is_map_visible and hasattr(game_state.game, 'game_map'):
                from ..config.constants import SCREEN_WIDTH, SCREEN_HEIGHT, MODULE_WIDTH

                # Check for map on left side (includes full screen if left is map)
                if game_state.left_side_mode == 'map':
                    left_rect = pygame.Rect(0, 60, MODULE_WIDTH, SCREEN_HEIGHT - 120)
                    if game_state.left_side_mode == game_state.right_side_mode:
                        left_rect.width = MODULE_WIDTH * 2

                    if left_rect.collidepoint(mouse_pos):
                        game_state.game.game_map.handle_zoom(event.y, bool(pygame.key.get_mods() & pygame.KMOD_CTRL))
                        return self.running

                # Check for map on right side
                if game_state.right_side_mode == 'map':
                    right_rect = pygame.Rect(MODULE_WIDTH, 60, MODULE_WIDTH, SCREEN_HEIGHT - 120)
                    if right_rect.collidepoint(mouse_pos):
                        game_state.game.game_map.handle_zoom(event.y, bool(pygame.key.get_mods() & pygame.KMOD_CTRL))
                        return self.running

            # Over a card of the market view's trade desk the wheel changes its quantity (by ten with Shift)
            if not game_state.info_window:
                for card_rect, section in getattr(game_state, 'trade_cards', []):
                    good_name = game_state.input_fields.get(f'good_{section}', '')
                    if card_rect.collidepoint(mouse_pos) and good_name:
                        text = game_state.input_fields.get(f'quantity_{section}', '')
                        step = event.y * (10 if pygame.key.get_mods() & pygame.KMOD_SHIFT else 1)
                        game_state.mouse_clicked_on = "none"
                        game_state.set_trade_quantity(good_name, (int(text) if text.isdigit() else 0) + step)
                        return self.running

            # Check if detail panel is visible and mouse is over it
            if hasattr(game_state, "detail_panel") and game_state.detail_panel is not None and game_state.detail_panel.visible and game_state.detail_panel.rect.collidepoint(mouse_pos):
                game_state.detail_panel.scroll_offset = max(0, min(game_state.detail_panel.scroll_offset - event.y * scroll_speed, game_state.detail_panel.max_scroll))
            elif game_state.depot_scroll_rect is not None and game_state.depot_scroll_rect.collidepoint(mouse_pos):
                # The depot's accounts (draw_depot_view keeps the offset in bounds)
                game_state.depot_scroll_offset = max(0, game_state.depot_scroll_offset - event.y * scroll_speed)

        return self.running

    def _apply_info_window_choice(self, choice: Optional[str], game_state: Any) -> None:
        """Execute the action behind a button of the active info window.

        Shared by mouse clicks and keyboard confirmation, so both routes behave
        identically.
        """
        if not choice:
            return

        if choice == "Quit":
            self.running = False
        elif choice == "Yes":
            game_state.return_to_main_menu = True
            self.running = False
        elif choice in ("Back", "No", "Save and Close", "Discard", "OK", "Cancel"):
            if hasattr(game_state.info_window, 'restore_time_level'):
                game_state.time_level = game_state.info_window.restore_time_level
            game_state.info_window = None
        elif isinstance(choice, str) and choice.startswith("save_slot_"):
            slot = int(choice.rsplit("_", 1)[1])
            save_name = getattr(game_state.info_window, "save_name", "")
            screenshot = getattr(game_state.info_window, "screenshot", None)
            try:
                game_state.game.write_save(slot, save_name, screenshot)
                game_state.info_window = None
                game_state.show_hint(f"Game saved to Slot {slot}.")
            except Exception as e:
                game_state.info_window = None
                game_state.show_warning(f"Save failed: {e}")
        elif isinstance(choice, str) and choice.startswith("load_slot_"):
            slot = int(choice.rsplit("_", 1)[1])
            game_state._pending_load_slot = slot
            game_state.info_window = InfoWindow(
                game_state.screen,
                "Load game?\nCurrent progress will be lost.",
                ["No", "Load"],
                game_state.font,
                game_state.game,
            )
        elif choice == "Load":
            slot = getattr(game_state, "_pending_load_slot", None)
            if slot is not None:  # slot 0 is the autosave
                from ..persistence.save_manager import load_game as _load
                try:
                    data = _load(slot)
                    game_state.game.restore_loaded_save(data)
                    game_state.game.reset_autosave_timer()
                    game_state.info_window = None
                    game_state._pending_load_slot = None
                    game_state.show_hint("Game loaded.")
                except Exception as e:
                    game_state.info_window = None
                    game_state._pending_load_slot = None
                    game_state.show_warning(f"Load failed: {e}")


def toggle_pin_at(game_state: Any, pos: Tuple[int, int]) -> bool:
    """Pin the good whose box in the market view is at *pos* to the top bar, or unpin it.

    The top bar shows the goods the player holds and the pinned ones, in goods.json order.

    Returns:
        Whether a good's box was there.
    """
    for box, target in getattr(game_state, "image_boxes", []):
        if box.collidepoint(pos) and not isinstance(target, int):
            pinned = game_state.pinned_goods
            if target.name in pinned:
                pinned.remove(target.name)
            else:
                pinned.append(target.name)
            return True
    return False
