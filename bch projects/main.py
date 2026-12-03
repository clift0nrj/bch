#!/usr/bin/env python

import math
import SimpleITK as sitk


def run2D():

    print("\nRunning 2D example...")

    fixed = sitk.Image(100,100,sitk.sitkUInt8)
    moving = sitk.Image(100,100,sitk.sitkUInt8)

    fixed[11:20,11:20] = 200
    moving[51:60,51:60] = 69

    fixed_landmarks = [
        10,10,
        20,10,
        20,20
    ]

    moving_landmarks = [
        50,50,
        60,50,
        60,60
    ]

    initializer = sitk.LandmarkBasedTransformInitializerFilter()

    initializer.SetFixedLandmarks(fixed_landmarks)
    initializer.SetMovingLandmarks(moving_landmarks)

    transform = sitk.Euler2DTransform()

    output_transform = initializer.Execute(transform)

    print(output_transform)

    output = sitk.Resample(
        moving,
        fixed,
        output_transform,
        sitk.sitkLinear,
        150,
        moving.GetPixelID()
    )

    sitk.WriteImage(output,"landmark_example.png")
    sitk.WriteTransform(output_transform,"landmark2D.tfm")

    print("2D image saved.")



def run3D():

    print("\nRunning 3D example...")

    fixed = sitk.Image([100,100,100],sitk.sitkUInt8)
    moving = sitk.Image([100,100,100],sitk.sitkUInt8)

    fixed[10:20,10:20,10:20] = 255
    moving[50:60,50:60,40:50] = 255


    fixed_landmarks = [

        10, 10, 10,
        20, 10, 10,
        20, 20, 10,
        10, 20, 10,

        10, 10, 20,
        20, 10, 20,
        20, 20, 20,
        10, 20, 20
    ]


    moving_landmarks = [

        50, 50, 40,
        60, 50, 40,
        60, 60, 40,
        50, 60, 40,

        50, 50, 50,
        60, 50, 50,
        60, 60, 50,
        50, 60, 50
    ]

    initializer = sitk.LandmarkBasedTransformInitializerFilter()

    initializer.SetFixedLandmarks(fixed_landmarks)
    initializer.SetMovingLandmarks(moving_landmarks)

    transform = sitk.VersorRigid3DTransform()

    output_transform = initializer.Execute(transform)

    print(output_transform)

    rotation = output_transform.GetParameters()[:3]

    translation = output_transform.GetTranslation()

    print("Rotation (radians):",rotation)
    print("Rotation (degrees):",
          [math.degrees(r) for r in rotation])
    print("Translation:",translation)

    output = sitk.Resample(
        moving,
        fixed,
        output_transform,
        sitk.sitkLinear,
        0,
        moving.GetPixelID()
    )

    sitk.WriteImage(fixed, "fixed.nii")
    sitk.WriteImage(moving, "moving.nii")
    sitk.WriteImage(output, "registered.nii")
    sitk.WriteTransform(output_transform,"landmark3D.tfm")

    print("3D image saved.")

if __name__ == "__main__":

    run2D()

    run3D()

    print("\nFinished.")