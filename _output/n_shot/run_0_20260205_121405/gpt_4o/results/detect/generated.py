#! pylint: skip-file
# type: ignore

class DetectAction(ActionDesignatorDescription):
    """
    Designator to let the robot perform a detection action.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Action class for the Detect action.
        """

        target_area: Pose
        """
        The area where the detection should be performed, given as a 6D pose.
        """

        detection_type: str
        """
        The type of detection to perform, e.g., 'object', 'person'.
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the detection action using the specified target area and detection type.
            """
            DetectionMotion(target=self.target_area, detection_type=self.detection_type).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            raise NotImplementedError()

    def __init__(self, target_areas: List[Pose], detection_types: List[str], resolver=None):
        """
        Initialize the DetectAction with target areas and detection types.

        :param target_areas: List of possible target areas for detection.
        :param detection_types: List of possible detection types.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(DetectAction, self).__init__(resolver)
        self.target_areas: List[Pose] = target_areas
        self.detection_types: List[str] = detection_types

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameters.

        :return: A performable designator
        """
        return self.Action(self.target_areas[0], self.detection_types[0])