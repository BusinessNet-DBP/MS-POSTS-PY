from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class PerfilOut(BaseModel):
    nombre:   Optional[str] = None
    apellido: Optional[str] = None
    foto_url: Optional[str] = None
    class Config:
        from_attributes = True


class RespuestaOut(BaseModel):
    id:             int
    usuario_id:     int
    contenido:      str
    fecha_creacion: datetime
    perfil:         Optional[PerfilOut] = None
    likes_count:    int = 0
    liked_by_me:    bool = False
    class Config:
        from_attributes = True


class ComentarioOut(BaseModel):
    id:             int
    usuario_id:     int
    contenido:      str
    fecha_creacion: datetime
    perfil:         Optional[PerfilOut] = None
    likes_count:    int = 0
    liked_by_me:    bool = False
    respuestas:     List[RespuestaOut] = []
    class Config:
        from_attributes = True


class PublicacionOut(BaseModel):
    id:             int
    usuario_id:     int
    contenido:      str
    imagen_url:     Optional[str] = None
    video_url:      Optional[str] = None
    categoria:      Optional[str] = "general"
    fecha_creacion: datetime
    perfil:         Optional[PerfilOut] = None
    likes_count:    int = 0
    liked_by_me:    bool = False
    comentarios:    List[ComentarioOut] = []
    vistas:         int = 0
    relevancia:     float = 0
    class Config:
        from_attributes = True


class ComentarioCreate(BaseModel):
    contenido: str


class RespuestaCreate(BaseModel):
    contenido: str


class PublicacionUpdate(BaseModel):
    contenido: Optional[str] = None
    categoria: Optional[str] = None


class LikeOut(BaseModel):
    publicacion_id: int
    activo:         bool
    likes_count:    int


class ComentarioLikeOut(BaseModel):
    comentario_id: int
    activo:        bool
    likes_count:   int


class SeguidorOut(BaseModel):
    usuario_id:       int
    siguiendo:        bool
    seguidores_count: int
    siguiendo_count:  int