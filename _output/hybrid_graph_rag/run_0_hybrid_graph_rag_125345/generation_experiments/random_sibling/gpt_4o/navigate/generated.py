# pylint: skip-file
# type: ignore

# Generated: NavigateAction
# Exemplar: ParkArmsAction
# Valid: True

class NavigateAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        destination: Location
        """
        Entry from the enum for the target location to navigate to
        """
        
        @with_tree
        def perform(self) -> None:
            # Create the keyword arguments
            kwargs = {}

            # Add target location
            kwargs["target_location"] = self.destination

            # Add speed if specified
            if self.speed is not None:
                kwargs["speed"] = self.speed

            NavigateMotion(**kwargs).resolve().perform()

        def to_sql(self) -> ORMNavigateAction:
            return ORMNavigateAction(self.destination)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, destination: str, resolver=None):
        super().__init__(resolver)
        self.destination: str = destination

    def ground(self) -> Action:
        return self.Action(self.destination)