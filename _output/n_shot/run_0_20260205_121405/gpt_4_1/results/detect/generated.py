#! pylint: skip-file
# type: ignore

class DetectAction(ActionDesignatorDescription):
    """
    Designator to let the robot perform a detection action on an object or at a location.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Action class for the Detect action.
        """

        target: Union[
            ObjectDesignatorDescription.Object, Pose
        ]
        """
        The object or location to detect.
        """

        sensor: str
        """
        The sensor to use for detection (e.g., 'head_camera', 'wrist_camera').
        """

        detection_type: str
        """
        The type of detection to perform (e.g., 'object', 'feature', 'person').
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the detection action using the specified sensor and detection type.
            """
            # If the target is a pose, look at it first
            if isinstance(self.target, Pose):
                LookingMotion(target=self.target).resolve().perform()
            elif hasattr(self.target, "pose"):
                # If the target is an object designator, look at its pose
                LookingMotion(target=self.target.pose).resolve().perform()
            # Perform the detection (placeholder for actual detection logic)
            DetectionMotion(
                target=self.target,
                sensor=self.sensor,
                detection_type=self.detection_type,
            ).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(
        self,
        targets: List[Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object, Pose]],
        sensors: List[str],
        detection_types: List[str],
        resolver=None,
    ):
        """
        Initialize the DetectAction with targets, sensors, and detection types.

        :param targets: List of possible object designators or poses to detect.
        :param sensors: List of possible sensors to use for detection.
        :param detection_types: List of possible detection types.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(DetectAction, self).__init__(resolver)
        self.targets: List[Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object, Pose]] = targets
        self.sensors: List[str] = sensors
        self.detection_types: List[str] = detection_types

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entries from the lists of possible parameters.

        :return: A performable designator
        """
        target = self.targets[0]
        if isinstance(target, (ObjectDesignatorDescription,)):
            target = target.resolve()
        return self.Action(target, self.sensors[0], self.detection_types[0])

    def __iter__(self):
        for target, sensor, detection_type in itertools.product(self.targets, self.sensors, self.detection_types):
            t = target
            if isinstance(t, (ObjectDesignatorDescription,)):
                t = t.resolve()
            yield self.Action(t, sensor, detection_type)