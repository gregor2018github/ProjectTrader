from typing import Optional, Tuple
from ..config.constants import START_X_POSITION, START_Y_POSITION
from .bucket import Bucket
from .figurines.humans.hair import DEFAULT_HAIR

class Player:
    """Represents the player in the game, managing their status, reputation, and finances.
    
    The Player class tracks the player's name, score, reputation, cost of living,
    and their current position in the game world.
    """
    
    def __init__(self, name: str, cost_of_living: float) -> None:
        """Initialize the player with basic stats.
        
        Args:
            name: The player's name.
            cost_of_living: The initial daily cost of living.
        """
        self.name: str = name
        self.hair: str = DEFAULT_HAIR   # the hair colour, chosen with the name (figurines/humans/hair.py)
        self.score: int = 0
        self.reputation: float = 0.0   # raised by gifts, fading each season; one of the merchant rank's conditions
        self.tiredness: float = 0.0    # 0 rested to 1 worn out: rises with the hours up, falls by resting (models/rest.py)
        # What the last meal at a tavern does for some hours (models/meal_effects.py), or None
        self.meal = None
        # Rooms booked at the inns: the tavern's Tiled name to when the room is up (models/inn_rooms.py)
        self.rooms = {}
        # The tools the player owns, shown in their inventory: the building hammer (ui/helper_modules/building_hammer.py)
        # the felling axe (ui/helper_modules/felling_axe.py) and the bucket (ui/helper_modules/water_bucket.py)
        self.tools = ["building_hammer", "felling_axe", "bucket"]
        # What is in the bucket, in litres (models/bucket.py)
        self.bucket = Bucket()
        self.daily_cost_of_living: float = cost_of_living
        self.position: Tuple[int, int] = (START_X_POSITION, START_Y_POSITION)  # Starting position from constants
        self.in_market_area: bool = False
        self.market_area: Optional[str] = None  # Name of the market area the player is in

    def add_score(self, score: int) -> None:
        """Add points to the player's total score.
        
        Args:
            score: The number of points to add.
        """
        self.score += score
    
    def change_reputation(self, reputation: float) -> None:
        """Modify the player's reputation score.
        
        Args:
            reputation: The amount to change reputation by (positive or negative).
        """
        self.reputation += reputation

    def change_daily_cost_of_living(self, cost: float) -> None:
        """Update the player's daily cost of living expenses.
        
        Args:
            cost: The amount to change the daily cost by.
        """
        self.daily_cost_of_living += cost

    def __str__(self) -> str:
        """Return a string representation of the player's status."""
        return f"{self.name} has {self.score} points"