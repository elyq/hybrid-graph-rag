# pylint: skip-file
# type: ignore

# Generated: MoveTorsoAction
# Exemplar: NavigateAction
# Valid: True

class MoveTorsoAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_height: float
        """
        Height to which the torso should be moved
        """
        target_pitch: float
        """
        Pitch to which the torso should be moved
        """
        target_yaw: float
        """
        Yaw to which the torso should be moved
        """
        speed: float
        """
        Speed at which the torso should be moved
        """
        @with_tree
        def perform(self) -> None:
            MoveTorso(self.target_height, self.target_pitch, self.target_yaw, self.speed).resolve().perform()
        def to_sql(self) -> ORMMoveTorsoAction:
            return ORMMoveTorsoAction()
        def insert(self, session, *args, **kwargs) -> ORMMoveTorsoAction:
            # initialize position
            position = Position(self.target_height, self.target_pitch, self.target_yaw)

            # add it to the database and get the primary key
            session.add(position)
            session.commit()

            # create the move torso action orm object
            action = super().insert(session)

            # set foreign key
            action.position = position.id

            # add it to the db
            session.add(action)
            session.commit()

            return action

    def __init__(self, target_locations: List[Pose], resolver=None):
        super(MoveTorsoAction, self).__init__(resolver)
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        return self.Action(self.target_locations[0].height, self.target_locations[0].pitch, self.target_locations[0].yaw, 1.0)