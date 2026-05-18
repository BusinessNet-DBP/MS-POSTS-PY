import os, shutil, uuid, unicodedata, re
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose import JWTError, jwt

from src.database import get_db
from src.models.publicacion import (Publicacion, Comentario, Respuesta,
                                     LikeComentario, Like, Seguidor, Usuario)
from src.schemas.posts import (PublicacionOut, ComentarioOut, ComentarioCreate,
                                RespuestaCreate, RespuestaOut, PublicacionUpdate,
                                LikeOut, ComentarioLikeOut, SeguidorOut)
from src.config import settings

router   = APIRouter(prefix="/api/v1/posts", tags=["posts"])
security = HTTPBearer()

UPLOAD_DIR = settings.UPLOAD_DIR
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ════════════════════════════════════════════════════════════════════════════
# FILTRO DE CONTENIDO
# ════════════════════════════════════════════════════════════════════════════

PALABRAS_PROHIBIDAS = [
    # Español España
    "puta","puto","perra","hijueputa","malparido","malparida","gonorrea",
    "hijodeput","marica","maricon","mierda","culo","coño","verga","pene",
    "polla","pija","concha","pendejo","pendeja","idiota","imbecil","cabron",
    "follar","zorra","prostituta","prostitucion","violacion","violar","violador",
    "pornografia","porno","masturbacion","masturbar","hdp","hpta","hijodeputa",
    # Colombia
    "hp","hpta","hijueputa","hijueputas","malparido","malparida",
    "pirobo","piroba","pirobos","pirobas","cagada","cagado","mondá","monda",
    "mamagüevo","mamahuevo","mamaguevo","chucha","mamasita",
    "jueputa","jueputas","juepucha","culicagado","culicagada",
    # México
    "chinga tu madre","chingada madre","pinche","culero","culera",
    "mamada","mamar","culear","culeado","culeada","ojete","ojetes",
    "chingada","chingado","putamadre","puta madre",
    # Argentina / Uruguay
    "boludo","boluda","pelotudo","pelotuda","forro","forra",
    "cagon","cagona","hdp","hijo de puta","hija de puta",
    "conchuda","conchudo","la concha de tu madre",
    # Venezuela
    "coñoetumadre","coño de tu madre","pajuo","pajua",
    "mamaguevo","mamabicho","singao","singada","singar",
    # Chile
    "hueon","huevón","huevona","culiao","culiado","culiada",
    "weon","weona","maraco","maraca","conchatumadre","ctm","chucha tu madre",
    # Perú
    "cojudo","cojuda","cojudos","cojudas","huevada","huevadas","picha",
    # General latam
    "huevon","huevona","güevon","güevona","pajero","pajera",
    "tetona","reconcha","reconchuda","lambucio",
    # Violencia
    "matar","matate","matense","muérete","muerate","muerte a",
    "te voy a matar","voy a matarte","te mato","asesino","asesina","asesinar",
    # Inglés
    "fuck","fucker","fucking","fucked","fck",
    "shit","bullshit","bitch","bastard","asshole","dick","cock",
    "pussy","cunt","twat","whore","slut","nigger","nigga",
    "kill yourself","kys","rape","rapist","raping",
    "porn","pornography","masturbate","faggot","fag","retard",
    # Portugués
    "porra","caralho","merda","foda","fodase","viado","buceta",
    "piroca","putaria","vai se foder","filho da puta","fdp",
    # Francés
    "merde","putain","connard","connasse","salope","encule","nique",
    # Alemán
    "scheisse","ficken","wichser","hurensohn","arschloch","schlampe","fotze",
    # Italiano
    "cazzo","vaffanculo","stronzo","stronza","puttana","minchia",
]


def _normalizar(texto: str) -> str:
    return (
        unicodedata.normalize("NFD", texto.lower())
        .encode("ascii", "ignore")
        .decode()
        .replace("*", "")
        .replace("!", "")
        .replace("@", "a")
        .replace("$", "s")
        .replace("0", "o")
        .replace("1", "i")
        .replace("3", "e")
    )


def contiene_contenido_prohibido(texto: str) -> bool:
    texto_norm = _normalizar(texto)
    for palabra in PALABRAS_PROHIBIDAS:
        if _normalizar(palabra) in texto_norm:
            return True
    return False


# ════════════════════════════════════════════════════════════════════════════
# AUTH
# ════════════════════════════════════════════════════════════════════════════

def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> int:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id = payload.get("sub") or payload.get("id")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Token inválido")
        return int(user_id)
    except JWTError:
        raise HTTPException(status_code=401, detail="Token expirado o inválido")


# ════════════════════════════════════════════════════════════════════════════
# MEDIA
# ════════════════════════════════════════════════════════════════════════════

def save_upload(file: UploadFile, subfolder: str) -> str:
    ext      = os.path.splitext(file.filename)[1]
    filename = f"{uuid.uuid4().hex}{ext}"
    dest     = os.path.join(UPLOAD_DIR, subfolder, filename)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as buf:
        shutil.copyfileobj(file.file, buf)
    return f"/static/{subfolder}/{filename}"


# ════════════════════════════════════════════════════════════════════════════
# HELPERS DE RESPUESTA
# ════════════════════════════════════════════════════════════════════════════

def perfil_dict(usuario) -> dict:
    if not usuario:
        return {"nombre": "Usuario", "apellido": None, "foto_url": None}
    nombre = (usuario.nombre_negocio if usuario.tipo_cuenta == "empresa"
              else usuario.nombre_completo) or usuario.email
    return {"nombre": nombre, "apellido": None, "foto_url": usuario.foto_perfil}


def build_comentario_out(c: Comentario, usuario_id: int) -> dict:
    likes_activos  = [l for l in c.likes if l.activo]
    respuestas_out = [
        {
            "id":             r.id,
            "usuario_id":     r.usuario_id,
            "contenido":      r.contenido,
            "fecha_creacion": r.fecha_creacion,
            "perfil":         perfil_dict(r.usuario),
            "likes_count":    0,
            "liked_by_me":    False,
        }
        for r in c.respuestas if r.deleted_at is None
    ]
    return {
        "id":             c.id,
        "usuario_id":     c.usuario_id,
        "contenido":      c.contenido,
        "fecha_creacion": c.fecha_creacion,
        "perfil":         perfil_dict(c.usuario),
        "likes_count":    len(likes_activos),
        "liked_by_me":    any(l.usuario_id == usuario_id and l.activo for l in c.likes),
        "respuestas":     respuestas_out,
    }


def build_post_out(pub: Publicacion, usuario_id: int) -> dict:
    likes_activos   = [l for l in pub.likes if l.activo]
    comentarios_out = [
        build_comentario_out(c, usuario_id)
        for c in pub.comentarios if c.deleted_at is None
    ]
    likes_count = len(likes_activos)
    vistas      = pub.vistas or 0
    relevancia  = likes_count * 3 + len(comentarios_out) * 2 + vistas * 0.1
    return {
        "id":             pub.id,
        "usuario_id":     pub.usuario_id,
        "contenido":      pub.contenido,
        "imagen_url":     pub.imagen_url,
        "video_url":      pub.video_url,
        "categoria":      pub.categoria or "general",
        "fecha_creacion": pub.fecha_creacion,
        "vistas":         vistas,
        "relevancia":     relevancia,
        "perfil":         perfil_dict(pub.usuario),
        "likes_count":    likes_count,
        "liked_by_me":    any(l.usuario_id == usuario_id and l.activo for l in pub.likes),
        "comentarios":    comentarios_out,
    }


# ════════════════════════════════════════════════════════════════════════════
# PUBLICACIONES
# ════════════════════════════════════════════════════════════════════════════

@router.get("/", response_model=List[PublicacionOut])
def get_posts(
    tab:        str           = Query("recientes", enum=["recientes","siguiendo","explorar"]),
    categoria:  Optional[str] = Query(None),
    db:         Session       = Depends(get_db),
    usuario_id: int           = Depends(get_current_user_id),
):
    q = db.query(Publicacion).filter(Publicacion.deleted_at.is_(None))
    if tab == "siguiendo":
        ids = [s.seguido_id for s in
               db.query(Seguidor).filter(Seguidor.seguidor_id == usuario_id).all()]
        if not ids:
            return []
        q = q.filter(Publicacion.usuario_id.in_(ids))
    elif tab == "explorar":
        if categoria and categoria != "todos":
            q = q.filter(Publicacion.categoria == categoria)
    posts_out = [build_post_out(p, usuario_id) for p in q.all()]
    posts_out.sort(
        key=lambda x: x["fecha_creacion"] if tab == "recientes" else x["relevancia"],
        reverse=True,
    )
    return posts_out


@router.post("/", response_model=PublicacionOut, status_code=status.HTTP_201_CREATED)
def create_post(
    contenido:  str                  = Form(...),
    categoria:  str                  = Form("general"),
    media:      Optional[UploadFile] = File(None),
    db:         Session              = Depends(get_db),
    usuario_id: int                  = Depends(get_current_user_id),
):
    if contiene_contenido_prohibido(contenido):
        raise HTTPException(status_code=422,
            detail="Tu publicación viola nuestras políticas de comunidad.")

    imagen_url = video_url = None
    if media and media.filename:
        ct = media.content_type or ""
        if ct.startswith("image/"):
            imagen_url = save_upload(media, "images")
        elif ct.startswith("video/"):
            video_url = save_upload(media, "videos")
        else:
            raise HTTPException(status_code=400, detail="Tipo de archivo no soportado")

    nueva = Publicacion(usuario_id=usuario_id, contenido=contenido,
                        imagen_url=imagen_url, video_url=video_url, categoria=categoria)
    db.add(nueva)
    db.commit()
    pub = db.query(Publicacion).filter(Publicacion.id == nueva.id).first()
    return build_post_out(pub, usuario_id)


@router.put("/{post_id}", response_model=PublicacionOut)
def edit_post(
    post_id:    int,
    body:       PublicacionUpdate,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    pub = db.query(Publicacion).filter(
        Publicacion.id == post_id, Publicacion.deleted_at.is_(None)
    ).first()
    if not pub:
        raise HTTPException(status_code=404, detail="No encontrada")
    if pub.usuario_id != usuario_id:
        raise HTTPException(status_code=403, detail="Sin permiso")
    if body.contenido is not None:
        if contiene_contenido_prohibido(body.contenido):
            raise HTTPException(status_code=422,
                detail="Tu publicación viola nuestras políticas de comunidad.")
        pub.contenido = body.contenido
    if body.categoria is not None:
        pub.categoria = body.categoria
    db.commit()
    pub = db.query(Publicacion).filter(Publicacion.id == post_id).first()
    return build_post_out(pub, usuario_id)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id:    int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    pub = db.query(Publicacion).filter(
        Publicacion.id == post_id, Publicacion.deleted_at.is_(None)
    ).first()
    if not pub:
        raise HTTPException(status_code=404, detail="No encontrada")
    if pub.usuario_id != usuario_id:
        raise HTTPException(status_code=403, detail="Sin permiso")
    pub.deleted_at = datetime.utcnow()
    db.commit()


@router.post("/{post_id}/view", status_code=status.HTTP_204_NO_CONTENT)
def register_view(
    post_id:    int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    pub = db.query(Publicacion).filter(
        Publicacion.id == post_id, Publicacion.deleted_at.is_(None)
    ).first()
    if not pub:
        raise HTTPException(status_code=404, detail="No encontrada")
    pub.vistas = (pub.vistas or 0) + 1
    db.commit()


# ════════════════════════════════════════════════════════════════════════════
# LIKES PUBLICACIÓN
# ════════════════════════════════════════════════════════════════════════════

@router.post("/{post_id}/like", response_model=LikeOut)
def toggle_like(
    post_id:    int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    pub = db.query(Publicacion).filter(
        Publicacion.id == post_id, Publicacion.deleted_at.is_(None)
    ).first()
    if not pub:
        raise HTTPException(status_code=404, detail="No encontrada")
    like = db.query(Like).filter(
        Like.usuario_id == usuario_id, Like.publicacion_id == post_id
    ).first()
    if like:
        like.activo = not like.activo
    else:
        like = Like(usuario_id=usuario_id, publicacion_id=post_id, activo=True)
        db.add(like)
    db.commit()
    count = db.query(Like).filter(
        Like.publicacion_id == post_id, Like.activo == True
    ).count()
    return {"publicacion_id": post_id, "activo": like.activo, "likes_count": count}


# ════════════════════════════════════════════════════════════════════════════
# COMENTARIOS
# ════════════════════════════════════════════════════════════════════════════

@router.post("/{post_id}/comment", response_model=ComentarioOut,
             status_code=status.HTTP_201_CREATED)
def add_comment(
    post_id:    int,
    body:       ComentarioCreate,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    pub = db.query(Publicacion).filter(
        Publicacion.id == post_id, Publicacion.deleted_at.is_(None)
    ).first()
    if not pub:
        raise HTTPException(status_code=404, detail="Publicación no encontrada")
    if contiene_contenido_prohibido(body.contenido):
        raise HTTPException(status_code=422,
            detail="Tu comentario viola nuestras políticas de comunidad.")
    c = Comentario(usuario_id=usuario_id, publicacion_id=post_id, contenido=body.contenido)
    db.add(c)
    db.commit()
    c = db.query(Comentario).filter(Comentario.id == c.id).first()
    return build_comentario_out(c, usuario_id)


@router.delete("/{post_id}/comment/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    post_id:    int,
    comment_id: int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    c = db.query(Comentario).filter(
        Comentario.id == comment_id,
        Comentario.publicacion_id == post_id,
        Comentario.deleted_at.is_(None)
    ).first()
    if not c:
        raise HTTPException(status_code=404, detail="Comentario no encontrado")
    pub = db.query(Publicacion).filter(Publicacion.id == post_id).first()
    if c.usuario_id != usuario_id and pub.usuario_id != usuario_id:
        raise HTTPException(status_code=403, detail="Sin permiso")
    c.deleted_at = datetime.utcnow()
    db.commit()


@router.post("/{post_id}/comment/{comment_id}/like", response_model=ComentarioLikeOut)
def toggle_like_comment(
    post_id:    int,
    comment_id: int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    c = db.query(Comentario).filter(
        Comentario.id == comment_id, Comentario.deleted_at.is_(None)
    ).first()
    if not c:
        raise HTTPException(status_code=404, detail="Comentario no encontrado")
    like = db.query(LikeComentario).filter(
        LikeComentario.usuario_id    == usuario_id,
        LikeComentario.comentario_id == comment_id,
    ).first()
    if like:
        like.activo = not like.activo
    else:
        like = LikeComentario(usuario_id=usuario_id, comentario_id=comment_id, activo=True)
        db.add(like)
    db.commit()
    count = db.query(LikeComentario).filter(
        LikeComentario.comentario_id == comment_id, LikeComentario.activo == True
    ).count()
    return {"comentario_id": comment_id, "activo": like.activo, "likes_count": count}


@router.post("/{post_id}/comment/{comment_id}/reply",
             response_model=RespuestaOut, status_code=status.HTTP_201_CREATED)
def add_reply(
    post_id:    int,
    comment_id: int,
    body:       RespuestaCreate,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    c = db.query(Comentario).filter(
        Comentario.id == comment_id, Comentario.deleted_at.is_(None)
    ).first()
    if not c:
        raise HTTPException(status_code=404, detail="Comentario no encontrado")
    if contiene_contenido_prohibido(body.contenido):
        raise HTTPException(status_code=422,
            detail="Tu respuesta viola nuestras políticas de comunidad.")
    r = Respuesta(usuario_id=usuario_id, comentario_id=comment_id, contenido=body.contenido)
    db.add(r)
    db.commit()
    r = db.query(Respuesta).filter(Respuesta.id == r.id).first()
    return {
        "id":             r.id,
        "usuario_id":     r.usuario_id,
        "contenido":      r.contenido,
        "fecha_creacion": r.fecha_creacion,
        "perfil":         perfil_dict(r.usuario),
        "likes_count":    0,
        "liked_by_me":    False,
    }


@router.delete("/{post_id}/comment/{comment_id}/reply/{reply_id}",
               status_code=status.HTTP_204_NO_CONTENT)
def delete_reply(
    post_id:    int,
    comment_id: int,
    reply_id:   int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    r = db.query(Respuesta).filter(
        Respuesta.id == reply_id, Respuesta.deleted_at.is_(None)
    ).first()
    if not r:
        raise HTTPException(status_code=404, detail="Respuesta no encontrada")
    if r.usuario_id != usuario_id:
        raise HTTPException(status_code=403, detail="Sin permiso")
    r.deleted_at = datetime.utcnow()
    db.commit()


# ════════════════════════════════════════════════════════════════════════════
# SEGUIDORES
# ════════════════════════════════════════════════════════════════════════════

@router.post("/usuarios/{target_id}/follow", response_model=SeguidorOut)
def toggle_follow(
    target_id:  int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    if target_id == usuario_id:
        raise HTTPException(status_code=400, detail="No puedes seguirte a ti mismo")
    rel = db.query(Seguidor).filter(
        Seguidor.seguidor_id == usuario_id, Seguidor.seguido_id == target_id
    ).first()
    if rel:
        db.delete(rel)
        siguiendo = False
    else:
        db.add(Seguidor(seguidor_id=usuario_id, seguido_id=target_id))
        siguiendo = True
    db.commit()
    seg = db.query(Seguidor).filter(Seguidor.seguido_id  == target_id).count()
    siq = db.query(Seguidor).filter(Seguidor.seguidor_id == target_id).count()
    return {"usuario_id": target_id, "siguiendo": siguiendo,
            "seguidores_count": seg, "siguiendo_count": siq}


@router.get("/usuarios/{target_id}/follow-status", response_model=SeguidorOut)
def follow_status(
    target_id:  int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    siguiendo = db.query(Seguidor).filter(
        Seguidor.seguidor_id == usuario_id, Seguidor.seguido_id == target_id
    ).first() is not None
    seg = db.query(Seguidor).filter(Seguidor.seguido_id  == target_id).count()
    siq = db.query(Seguidor).filter(Seguidor.seguidor_id == target_id).count()
    return {"usuario_id": target_id, "siguiendo": siguiendo,
            "seguidores_count": seg, "siguiendo_count": siq}


@router.get("/usuarios/{target_id}/stats", response_model=SeguidorOut)
def user_stats(
    target_id:  int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    siguiendo = db.query(Seguidor).filter(
        Seguidor.seguidor_id == usuario_id, Seguidor.seguido_id == target_id
    ).first() is not None
    seg = db.query(Seguidor).filter(Seguidor.seguido_id  == target_id).count()
    siq = db.query(Seguidor).filter(Seguidor.seguidor_id == target_id).count()
    return {"usuario_id": target_id, "siguiendo": siguiendo,
            "seguidores_count": seg, "siguiendo_count": siq}


@router.get("/usuarios/{target_id}/seguidores")
def get_seguidores(
    target_id:  int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    rels = db.query(Seguidor).filter(Seguidor.seguido_id == target_id).all()
    return [r.seguidor_id for r in rels]


@router.get("/usuarios/{target_id}/siguiendo")
def get_siguiendo(
    target_id:  int,
    db:         Session = Depends(get_db),
    usuario_id: int     = Depends(get_current_user_id),
):
    rels = db.query(Seguidor).filter(Seguidor.seguidor_id == target_id).all()
    return [r.seguido_id for r in rels]