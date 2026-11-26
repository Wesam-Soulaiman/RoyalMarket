import ArrowDownwardRoundedIcon from '@mui/icons-material/ArrowDownwardRounded';
import ArrowUpwardRoundedIcon from '@mui/icons-material/ArrowUpwardRounded';
import CloudUploadRoundedIcon from '@mui/icons-material/CloudUploadRounded';
import DeleteOutlineRoundedIcon from '@mui/icons-material/DeleteOutlineRounded';
import ErrorOutlineRoundedIcon from '@mui/icons-material/ErrorOutlineRounded';
import StarOutlineRoundedIcon from '@mui/icons-material/StarOutlineRounded';
import StarRoundedIcon from '@mui/icons-material/StarRounded';
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Grid,
  IconButton,
  LinearProgress,
  Paper,
  Stack,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  catalogApi,
  normalizeApiError,
  type Product,
  type ProductImage,
} from '@royalmarket/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { type FileRejection, useDropzone } from 'react-dropzone';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import {
  maxProductImageBytes,
  moveProductImage,
  productImageFileError,
  productImagesQueryKey,
} from '@/features/catalog/products/productImages';
import { productQueryKey } from '@/features/catalog/products/productList';

interface ProductImagesEditorProps {
  organizationId: string;
  product: Product;
}

export function ProductImagesEditor({ organizationId, product }: ProductImagesEditorProps) {
  const { t, i18n } = useTranslation('products');
  const queryClient = useQueryClient();
  const [deleteTarget, setDeleteTarget] = useState<ProductImage | null>(null);
  const imagesKey = productImagesQueryKey(organizationId, product.id);
  const imagesQuery = useQuery({
    queryKey: imagesKey,
    queryFn: () => catalogApi.getProductImages(organizationId, product.id),
    initialData: product.images,
    refetchInterval: (query) =>
      query.state.data?.some((image) => ['pending', 'processing'].includes(image.status))
        ? 2000
        : false,
  });
  const images = imagesQuery.data ?? [];

  const refreshImages = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: imagesKey }),
      queryClient.invalidateQueries({ queryKey: productQueryKey(organizationId) }),
    ]);
  };

  const uploadMutation = useMutation({
    mutationFn: async (files: File[]) => {
      const uploaded: ProductImage[] = [];
      for (const file of files) {
        uploaded.push(
          await catalogApi.uploadProductImage(
            organizationId,
            product.id,
            file,
            product.name_ar,
            product.name_en,
          ),
        );
      }
      return uploaded;
    },
    onSuccess: async (uploaded) => {
      await refreshImages();
      toast.success(t('images.uploadSuccess', { count: uploaded.length }));
    },
    onError: (error) => {
      const details = normalizeApiError(error);
      toast.error(details.message || t('images.uploadError'));
    },
  });

  const orderMutation = useMutation({
    mutationFn: ({ ordered, primaryId }: { ordered: ProductImage[]; primaryId: string | null }) =>
      catalogApi.reorderProductImages(
        organizationId,
        product.id,
        ordered.map((image) => image.id),
        primaryId,
      ),
    onSuccess: refreshImages,
    onError: (error) => {
      const details = normalizeApiError(error);
      toast.error(details.message || t('images.orderError'));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (imageId: string) =>
      catalogApi.deleteProductImage(organizationId, product.id, imageId),
    onSuccess: async () => {
      setDeleteTarget(null);
      await refreshImages();
      toast.success(t('images.deleteSuccess'));
    },
    onError: (error) => {
      const details = normalizeApiError(error);
      toast.error(details.message || t('images.deleteError'));
    },
  });

  const isMutating =
    uploadMutation.isPending || orderMutation.isPending || deleteMutation.isPending;
  const primaryImageId = images.find((image) => image.is_primary)?.id ?? null;

  const uploadFiles = (files: File[]) => {
    if (files.length === 0) return;
    const fileError = productImageFileError(files);
    if (fileError) {
      toast.error(t(`images.${fileError}`));
      return;
    }
    uploadMutation.mutate(files);
  };

  const rejectFiles = (rejections: FileRejection[]) => {
    const hasOversizedFile = rejections.some(({ errors }) =>
      errors.some(({ code }) => code === 'file-too-large'),
    );
    toast.error(t(hasOversizedFile ? 'images.tooLarge' : 'images.invalidType'));
  };

  const { getInputProps, getRootProps, isDragAccept, isDragActive, isDragReject } = useDropzone({
    accept: {
      'image/jpeg': ['.jpg', '.jpeg'],
      'image/png': ['.png'],
      'image/webp': ['.webp'],
    },
    disabled: isMutating,
    maxSize: maxProductImageBytes,
    multiple: true,
    onDropAccepted: uploadFiles,
    onDropRejected: rejectFiles,
  });

  const moveImage = (currentIndex: number, nextIndex: number) => {
    const ordered = moveProductImage(images, currentIndex, nextIndex);
    if (ordered !== images) orderMutation.mutate({ ordered, primaryId: primaryImageId });
  };

  return (
    <Stack spacing={2}>
      <Box>
        <Typography variant="h6">{t('images.title')}</Typography>
        <Typography variant="body2" color="text.secondary">
          {t('images.description')}
        </Typography>
      </Box>

      <Paper
        {...getRootProps({ role: 'button', 'aria-label': t('images.dropzoneAria') })}
        variant="outlined"
        sx={(theme) => {
          const activeColor = isDragReject ? theme.palette.error.main : theme.palette.primary.main;
          return {
            position: 'relative',
            overflow: 'hidden',
            borderStyle: 'dashed',
            borderWidth: 2,
            borderColor: isDragActive ? activeColor : theme.palette.divider,
            bgcolor: isDragActive
              ? alpha(activeColor, 0.07)
              : alpha(theme.palette.primary.main, 0.02),
            cursor: isMutating ? 'not-allowed' : 'pointer',
            opacity: isMutating ? 0.72 : 1,
            transition: theme.transitions.create(
              ['border-color', 'background-color', 'box-shadow', 'transform'],
              { duration: theme.transitions.duration.shorter },
            ),
            transform: isDragAccept ? 'translateY(-2px)' : 'none',
            boxShadow: isDragAccept
              ? `0 12px 32px ${alpha(theme.palette.primary.main, 0.12)}`
              : 'none',
            '&:hover': isMutating
              ? undefined
              : {
                  borderColor: theme.palette.primary.main,
                  bgcolor: alpha(theme.palette.primary.main, 0.05),
                },
            '&:focus-visible': {
              outline: `3px solid ${alpha(theme.palette.primary.main, 0.28)}`,
              outlineOffset: 3,
            },
          };
        }}
      >
        <input {...getInputProps()} />
        <Stack
          spacing={1.25}
          sx={{ minHeight: 220, px: 3, py: 3.5, alignItems: 'center', justifyContent: 'center' }}
        >
          <Box
            sx={(theme) => ({
              width: 68,
              height: 68,
              borderRadius: 3,
              display: 'grid',
              placeItems: 'center',
              color: isDragReject ? 'error.main' : 'primary.main',
              bgcolor: alpha(
                isDragReject ? theme.palette.error.main : theme.palette.primary.main,
                0.1,
              ),
            })}
          >
            <CloudUploadRoundedIcon sx={{ fontSize: 38 }} />
          </Box>
          <Box sx={{ textAlign: 'center' }}>
            <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
              {isDragReject
                ? t('images.dragReject')
                : isDragAccept
                  ? t('images.dragAccept')
                  : t('images.dragTitle')}
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
              {t('images.dragSubtitle')}
            </Typography>
          </Box>
          <Box
            component="span"
            sx={{
              display: 'inline-flex',
              alignItems: 'center',
              minHeight: 36,
              px: 2,
              borderRadius: 2,
              bgcolor: 'primary.main',
              color: 'primary.contrastText',
              fontSize: '0.875rem',
              fontWeight: 700,
            }}
          >
            {t('images.browse')}
          </Box>
          <Typography variant="caption" color="text.secondary">
            {t('images.formats')}
          </Typography>
          {uploadMutation.isPending ? (
            <Box sx={{ width: 'min(100%, 360px)', textAlign: 'center' }}>
              <LinearProgress sx={{ mb: 0.75, borderRadius: 999 }} />
              <Typography variant="caption" color="text.secondary">
                {t('images.uploading')}
              </Typography>
            </Box>
          ) : null}
        </Stack>
      </Paper>
      {imagesQuery.isError ? <Alert severity="error">{t('images.loadError')}</Alert> : null}
      {images.length === 0 ? <Alert severity="info">{t('images.empty')}</Alert> : null}

      <Grid container spacing={1.5}>
        {images.map((image, index) => {
          const previewUrl = image.thumbnail_url ?? image.card_url;
          const altText =
            (i18n.resolvedLanguage === 'en' ? image.alt_text_en : image.alt_text_ar) ||
            (i18n.resolvedLanguage === 'en' ? product.name_en : product.name_ar);
          return (
            <Grid key={image.id} size={{ xs: 12, sm: 6, md: 4 }}>
              <Paper variant="outlined" sx={{ overflow: 'hidden', height: '100%' }}>
                <Box
                  sx={{
                    position: 'relative',
                    aspectRatio: '4 / 3',
                    bgcolor: 'action.hover',
                    display: 'grid',
                    placeItems: 'center',
                    overflow: 'hidden',
                  }}
                >
                  {previewUrl ? (
                    <Box
                      component="img"
                      src={previewUrl}
                      alt={altText}
                      loading="lazy"
                      width={image.thumbnail_width || image.card_width || image.original_width}
                      height={image.thumbnail_height || image.card_height || image.original_height}
                      sx={{ width: '100%', height: '100%', objectFit: 'contain' }}
                    />
                  ) : image.status === 'failed' ? (
                    <ErrorOutlineRoundedIcon color="error" sx={{ fontSize: 42 }} />
                  ) : (
                    <Box sx={{ width: '100%', height: '100%' }}>
                      <Skeleton height="100%" borderRadius={0} />
                    </Box>
                  )}
                  <Stack
                    direction="row"
                    spacing={0.5}
                    sx={{ position: 'absolute', insetInlineStart: 8, top: 8 }}
                  >
                    {image.is_primary ? (
                      <Chip size="small" color="primary" label={t('images.primary')} />
                    ) : null}
                    <Chip
                      size="small"
                      label={t(`images.status.${image.status}`)}
                      color={image.status === 'failed' ? 'error' : 'default'}
                    />
                  </Stack>
                </Box>

                <Stack spacing={1} sx={{ p: 1.25 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t('images.dimensions', {
                      width: image.original_width,
                      height: image.original_height,
                    })}
                  </Typography>
                  {image.status === 'failed' ? (
                    <Alert severity="error" sx={{ py: 0 }}>
                      {t('images.processingFailed')}
                    </Alert>
                  ) : null}
                  <Stack direction="row" spacing={0.25} sx={{ justifyContent: 'space-between' }}>
                    <Stack direction="row" spacing={0.25}>
                      <Tooltip title={t('images.moveEarlier')}>
                        <span>
                          <IconButton
                            size="small"
                            disabled={isMutating || index === 0}
                            onClick={() => moveImage(index, index - 1)}
                          >
                            <ArrowUpwardRoundedIcon fontSize="small" />
                          </IconButton>
                        </span>
                      </Tooltip>
                      <Tooltip title={t('images.moveLater')}>
                        <span>
                          <IconButton
                            size="small"
                            disabled={isMutating || index === images.length - 1}
                            onClick={() => moveImage(index, index + 1)}
                          >
                            <ArrowDownwardRoundedIcon fontSize="small" />
                          </IconButton>
                        </span>
                      </Tooltip>
                    </Stack>
                    <Stack direction="row" spacing={0.25}>
                      <Tooltip title={t(image.is_primary ? 'images.primary' : 'images.setPrimary')}>
                        <span>
                          <IconButton
                            size="small"
                            color={image.is_primary ? 'primary' : 'default'}
                            disabled={isMutating || image.is_primary}
                            onClick={() =>
                              orderMutation.mutate({ ordered: images, primaryId: image.id })
                            }
                          >
                            {image.is_primary ? (
                              <StarRoundedIcon fontSize="small" />
                            ) : (
                              <StarOutlineRoundedIcon fontSize="small" />
                            )}
                          </IconButton>
                        </span>
                      </Tooltip>
                      <Tooltip title={t('images.delete')}>
                        <IconButton
                          size="small"
                          color="error"
                          disabled={isMutating}
                          onClick={() => setDeleteTarget(image)}
                        >
                          <DeleteOutlineRoundedIcon fontSize="small" />
                        </IconButton>
                      </Tooltip>
                    </Stack>
                  </Stack>
                </Stack>
              </Paper>
            </Grid>
          );
        })}
      </Grid>

      <Dialog
        open={Boolean(deleteTarget)}
        onClose={deleteMutation.isPending ? undefined : () => setDeleteTarget(null)}
        fullWidth
        maxWidth="xs"
      >
        <DialogTitle>{t('images.deleteConfirmTitle')}</DialogTitle>
        <DialogContent>
          <DialogContentText>{t('images.deleteConfirmMessage')}</DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button color="inherit" onClick={() => setDeleteTarget(null)}>
            {t('cancel')}
          </Button>
          <Button
            color="error"
            variant="contained"
            disabled={!deleteTarget || deleteMutation.isPending}
            onClick={() => {
              if (deleteTarget) deleteMutation.mutate(deleteTarget.id);
            }}
          >
            {t('images.delete')}
          </Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}
