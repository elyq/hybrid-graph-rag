# pylint: skip-file
# type: ignore

# Generated: PickUpAction
# Exemplar: NavigateAction
# Valid: True

class PickUpAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_object: Object
        """
        Object that should be picked up by the robot
        """

        @with_tree
        def perform(self) -> None:
            PickUpMotion(self.target_object).resolve().perform()

        def to_sql(self) -> ORMPickUpAction:
            return ORMPickUpAction()

        def insert(self, session, *args, **kwargs) -> ORMPickUpAction:
            # initialize position and orientation
            position = Position(*self.target_object.pose.position_as_list())
            orientation = Quaternion(*self.target_object.pose.orientation_as_list())

            # add those to the database and get the primary keys
            session.add(position)
            session.add(orientation)
            session.commit()

            # create the pick up action orm object
            action = super().insert(session)

            # set foreign keys
            action.position = position.id
            action.orientation = orientation.id

            # add it to the db
            session.add(action)
            session.commit()

            return action

    def __init__(self, target_objects: List[Object], resolver=None):
        super(PickUpAction, self).__init__(resolver)
        self.target_objects: List[Object] = target_objects

    def ground(self) -> Action:
        return self.Action(self.target_objects[0])