# pylint: skip-file
# type: ignore

# Generated: MixingAction
# Exemplar: NavigateAction
# Valid: True

class MixingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        ingredients: List[str]
        """
        List of ingredients to be mixed
        """
        mixing_bowl_location: Pose
        """
        Location of the mixing bowl
        """
        mixing_duration: float
        """
        Duration for which the ingredients should be mixed
        """
        
        @with_tree
        def perform(self) -> None:
            MixingMotion(self.ingredients).resolve().perform()

        def to_sql(self) -> ORMMixingAction:
            return ORMMixingAction()

        def insert(self, session, *args, **kwargs) -> ORMMixingAction:
            # initialize ingredients and tool
            ingredients = Ingredients(*self.ingredients)
            tool = Tool(*self.ingredients)  # Assuming tool is related to ingredients

            # add those to the database and get the primary keys
            session.add(ingredients)
            session.add(tool)
            session.commit()

            # create the mixing action orm object
            action = super().insert(session)

            # set foreign keys
            action.ingredients = ingredients.id
            action.tool = tool.id

            # add it to the db
            session.add(action)
            session.commit()

            return action

    def __init__(self, ingredients: List[str], resolver=None):
        super(MixingAction, self).__init__(resolver)
        self.ingredients: List[str] = ingredients

    def ground(self) -> Action:
        return self.Action(self.ingredients[0])