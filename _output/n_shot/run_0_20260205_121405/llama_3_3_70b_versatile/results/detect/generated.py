class DetectAction(ActionDesignatorDescription):
    """
    Lets the robot detect an object.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_object: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be detected
        """

        @with_tree
        def perform(self) -> None:
            DetectMotion(target=self.target_object).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(self, target_objects: List[ObjectDesignatorDescription.Object], resolver=None):
        """
        Moves the head of the robot such that it points towards the given target object.

        :param target_objects: A list of possible objects to detect
        :param resolver: An alternative resolver that returns a performable designator for a list of possible target objects
        """
        super(DetectAction, self).__init__(resolver)
        self.target_objects: List[ObjectDesignatorDescription.Object] = target_objects

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entry in the list of possible target objects

        :return: A performable designator
        """
        return self.Action(self.target_objects[0])