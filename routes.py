from fastapi import APIRouter, Request, Depends, HTTPException, UploadFile,Query, Form
from sqlalchemy.orm import Session
from typing import List,Annotated
import service, models, schemas
from fastapi import Query
from database import SessionLocal, engine
from resources import ResourceManager

models.Base.metadata.create_all(bind=engine)

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Global resource manager instance
resource_manager = ResourceManager()

def get_resource_manager():
    return resource_manager

@router.get('/individuals/')
async def get_individuals(db: Session = Depends(get_db), resources: ResourceManager = Depends(get_resource_manager)):
    try:
        return await service.get_individuals(db, resources)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

@router.post('/cache-test')
async def post_cache_test(raw_data: schemas.PostCacheTest, db: Session = Depends(get_db), resources: ResourceManager = Depends(get_resource_manager)):
    try:
        return await service.post_cache_test(db, resources, raw_data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

@router.get('/individuals/id')
async def get_individuals_id(id: int, db: Session = Depends(get_db), resources: ResourceManager = Depends(get_resource_manager)):
    try:
        return await service.get_individuals_id(db, resources, id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

@router.put('/individuals/id/')
async def put_individuals_id(raw_data: schemas.PutIndividualsId, db: Session = Depends(get_db), resources: ResourceManager = Depends(get_resource_manager)):
    try:
        return await service.put_individuals_id(db, resources, raw_data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

@router.delete('/individuals/id')
async def delete_individuals_id(id: int, db: Session = Depends(get_db), resources: ResourceManager = Depends(get_resource_manager)):
    try:
        return await service.delete_individuals_id(db, resources, id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

@router.post('/user-prov-upload')
async def post_user_prov_upload(file_new: UploadFile, db: Session = Depends(get_db), resources: ResourceManager = Depends(get_resource_manager)):
    try:
        return await service.post_user_prov_upload(db, resources, file_new)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

@router.post('/individuals/')
async def post_individuals(raw_data: schemas.PostIndividuals, db: Session = Depends(get_db), resources: ResourceManager = Depends(get_resource_manager)):
    try:
        return await service.post_individuals(db, resources, raw_data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

@router.post('/file-upload')
async def post_file_upload(file_new: UploadFile, db: Session = Depends(get_db), resources: ResourceManager = Depends(get_resource_manager)):
    try:
        return await service.post_file_upload(db, resources, file_new)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

