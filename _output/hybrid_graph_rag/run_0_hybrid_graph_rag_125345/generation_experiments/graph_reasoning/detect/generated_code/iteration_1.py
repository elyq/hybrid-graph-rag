from dataclasses import dataclass
from typing import Optional

class DetectAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    @dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Inner Action class for DetectAction.

        Attributes:
            detection_target (str): The target to detect.
            detection_threshold (float): The confidence threshold for detection.
            camera_id (int): The ID of the camera to use for detection.
        """
        detection_target: str
        detection_threshold: float
        camera_id: int

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the detection action.

            This method captures an image from the specified camera, applies object detection algorithms,
            and checks if the detection confidence exceeds the threshold. If detected, it logs the result
            and triggers any subsequent actions.
            """
            # Capture an image from the specified camera
            image = LookingMotion(camera_id=self.camera_id).resolve().perform()

            # Apply object detection algorithms to the image
            detection_result = DetectingMotion(image=image).resolve().perform()

            # Check if the detection confidence exceeds the threshold
            if detection_result.confidence > self.detection_threshold:
                # Log the result and trigger any subsequent actions
                print(f"Detected {self.detection_target} with confidence {detection_result.confidence}")
                # Trigger subsequent actions (e.g., MoveArmJointsMotion)

        def to_sql(self) -> Optional[ORMDetectAction]:  # VERIFIED: Blueprint method
            """
            Convert the action to a SQL representation.

            Returns:
                ORMDetectAction: The SQL representation of the action.
            """
            return ORMDetectAction(self.detection_target, self.detection_threshold, self.camera_id)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> ORMDetectAction:  # VERIFIED: Blueprint method
            """
            Insert the action into the database.

            Args:
                session (sqlalchemy.orm.session.Session): The database session.
                **kwargs: Additional keyword arguments.

            Returns:
                ORMDetectAction: The inserted action.
            """
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, detection_target: str, detection_threshold: float, camera_id: int, resolver=None):  # VERIFIED: Blueprint method
        """
        Initialize the DetectAction.

        Args:
            detection_target (str): The target to detect.
            detection_threshold (float): The confidence threshold for detection.
            camera_id (int): The ID of the camera to use for detection.
            resolver: The resolver for the action.
        """
        super(DetectAction, self).__init__(resolver)
        self.detection_target = detection_target
        self.detection_threshold = detection_threshold
        self.camera_id = camera_id

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the action.

        Returns:
            Action: The grounded action.
        """
        return self.Action(self.detection_target, self.detection_threshold, self.camera_id)

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over the action.

        Yields:
            Action: The action.
        """
        yield self.Action(self.detection_target, self.detection_threshold, self.camera_id)