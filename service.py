from sqlalchemy.orm import Session, aliased
from database import SessionLocal
from sqlalchemy import and_, or_
from typing import *
from fastapi import Request, UploadFile, HTTPException
import models, schemas
import boto3
import jwt
from datetime import datetime
import requests
import math
import random
import asyncio
from pathlib import Path
from resources import ResourceManager

import httpx
from botocore.exceptions import ClientError


def convert_to_datetime(date_string):
    if "T" in date_string:
        try:
            return datetime.fromisoformat(date_string.replace("Z", "+00:00"))
        except ValueError:
            date_part = date_string.split("T")[0]
            try:
                return datetime.strptime(date_part, "%Y-%m-%d")
            except ValueError:
                return None
    else:
        try:
            return datetime.strptime(date_string, "%Y-%m-%d")
        except ValueError:
            return None


async def get_individuals(db: Session, resources: ResourceManager):
    res = {
        "status": 200,
        "message": "The request has been successfully processed",
        "data": {},
    }
    return res


async def post_cache_test(
    db: Session, resources: ResourceManager, raw_data: schemas.PostCacheTest
):
    value: str = raw_data.value

    # Cache Set Operation - Platform Provisioned
    try:
        resource_id, resource_type = resources.get_resource_info(
            "resource_cache_7e85adbe7fe44004a9a7bd7bac2c8382"
        )
        api_base_path = resources.get_api_base_path(resource_type)

        async with httpx.AsyncClient() as client:
            set_response = await client.post(
                f"{resources.platform_base_url}{api_base_path}/{resource_id}/keys/{meri_key}",
                headers=await resources.get_platform_auth_headers(),
                json={"value": value, "ttl": 86400, "metadata": {}},
            )

        if set_response.status_code in [200, 201]:
            response_data = set_response.json()
            cached_val = {
                "success": True,
                "key": meri_key,
                "value": value,
                "ttl": 86400,
                "size": response_data.get("size", len(str(value).encode("utf-8"))),
                "metadata": response_data.get("metadata", {}),
            }
        else:
            cached_val = {
                "success": False,
                "error": f"HTTP {set_response.status_code}: {set_response.text}",
                "key": meri_key,
            }
    except Exception as e:
        cached_val = {"success": False, "error": str(e), "key": meri_key}

    res = {
        "status": 200,
        "message": "The request has been successfully processed",
        "data": {"cached_val": cached_val},
    }
    return res


async def get_individuals_id(db: Session, resources: ResourceManager, id: int):

    query = db.query(models.Individuals)
    query = query.filter(and_(models.Individuals.id == id))

    individuals_one = query.first()

    individuals_one = (
        (
            individuals_one.to_dict()
            if hasattr(individuals_one, "to_dict")
            else vars(individuals_one)
        )
        if individuals_one
        else individuals_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"individuals_one": individuals_one},
    }
    return res


async def put_individuals_id(
    db: Session, resources: ResourceManager, raw_data: schemas.PutIndividualsId
):
    id: int = raw_data.id
    name: str = raw_data.name
    gender: str = raw_data.gender

    query = db.query(models.Individuals)
    query = query.filter(and_(models.Individuals.id == id))
    individuals_edited_record = query.first()

    if individuals_edited_record:
        for key, value in {"id": id, "name": name, "gender": gender}.items():
            setattr(individuals_edited_record, key, value)

        db.commit()
        db.refresh(individuals_edited_record)

        individuals_edited_record = (
            individuals_edited_record.to_dict()
            if hasattr(individuals_edited_record, "to_dict")
            else vars(individuals_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"individuals_edited_record": individuals_edited_record},
    }
    return res


async def delete_individuals_id(db: Session, resources: ResourceManager, id: int):

    query = db.query(models.Individuals)
    query = query.filter(and_(models.Individuals.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        individuals_deleted = record_to_delete.to_dict()
    else:
        individuals_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"individuals_deleted": individuals_deleted},
    }
    return res


async def post_user_prov_upload(
    db: Session, resources: ResourceManager, file_new: UploadFile
):

    # S3 Upload Operation - User Provisioned (Direct SDK)
    try:
        # Get credentials from ResourceManager
        resource_info = resources.get_resource_by_alias(
            "resource_storage_d119e76bf83143a2809ed4775a19fa31"
        )
        credentials = resource_info["credentials"]

        # Initialize S3 client with user-provided credentials
        s3_client = boto3.client(
            "s3",
            aws_access_key_id=credentials.get("aws_access_key_id"),
            aws_secret_access_key=credentials.get("aws_secret_access_key"),
            region_name=credentials.get("region", "us-east-1"),
        )

        # Upload file to S3 bucket - stream without loading into memory
        await file_new.seek(0)  # Reset file pointer
        object_key = f"meri_files/{file_new.filename}"

        # Get bucket name from credentials
        bucket_name = credentials.get("bucket_name", "None")

        # Use underlying file object for streaming (boto3 handles chunked reads)
        s3_client.put_object(
            Bucket=bucket_name,
            Key=object_key,
            Body=file_new.file,
            ContentType="application/octet-stream",
            StorageClass="STANDARD",
            Metadata={},
        )
        presigned_url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket_name, "Key": object_key},
            ExpiresIn=3600,
        )
        presigned_url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket_name, "Key": object_key},
            ExpiresIn=3600,
        )

        file_urllll = {
            "file_key": object_key,
            "file_url": presigned_url,
            "size": getattr(file_new.file, "size", None)
            or file_new.file.spool_max_size,
            "etag": put_response.get("ETag", "").strip('"'),
            "content_type": content_type,
            "expires_in": expires_in,
        }
    except ClientError as e:
        file_urllll = {"success": False, "error": str(e)}

    res = {
        "status": 200,
        "message": "The request has been successfully processed",
        "data": {"file_urlll": file_urllll},
    }
    return res


async def post_individuals(
    db: Session, resources: ResourceManager, raw_data: schemas.PostIndividuals
):
    name: str = raw_data.name
    gender: str = raw_data.gender

    record_to_be_added = {"name": name, "gender": gender}
    new_individuals = models.Individuals(**record_to_be_added)
    db.add(new_individuals)
    db.commit()
    db.refresh(new_individuals)
    individuals_inserted_record = new_individuals.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"individuals_inserted_record": individuals_inserted_record},
    }
    return res


async def post_file_upload(
    db: Session, resources: ResourceManager, file_new: UploadFile
):

    # S3 Upload Operation - Platform Provisioned
    resource_id, resource_type = resources.get_resource_info(
        "resource_storage_e3fe0857b61b410db2afc3f44f5f3426"
    )
    api_base_path = resources.get_api_base_path(resource_type)

    # Stream file without loading into memory
    await file_new.seek(0)  # Reset file pointer
    async with httpx.AsyncClient() as client:
        upload_params = {}
        upload_params["object_key"] = f"my_files/{file_new.filename}"

        upload_response = await client.post(
            f"{resources.platform_base_url}{api_base_path}/{resource_id}/files",
            headers=await resources.get_platform_auth_headers(),
            files={
                "file": (
                    upload_params.get("object_key", file_new.filename),
                    file_new.file,
                    file_new.content_type,
                )
            },
            params=upload_params,
        )
        response_data = upload_response.json()
    file_urlll = response_data.get("value", response_data)

    res = {
        "status": 200,
        "message": "The request has been successfully processed",
        "data": {"file_url": file_urlll},
    }
    return res
